"""中文字幕判定：优先用内置 WASM 模块统计字符，失败时回落到等价的 Python 实现。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Optional


WAT_FILE_NAME = "chinese_detect.wat"
ENGINE_VERSION = "1.1.0"

STAT_FIELDS = (
    "han", "kana", "hangul", "latin", "tag_like", "ascii", "lines", "sample", "printable",
)

# 判定前剔除的样式与时间轴标记，避免把特效占位符当成字母
_TAG_PATTERNS = (
    re.compile(r"\{[^{}]*\}"),
    re.compile(r"<[^<>]{0,40}>"),
    re.compile(r"\\[Nnh]"),
    re.compile(r"&[#a-zA-Z0-9]+;"),
    re.compile(r"\[[^\]]{0,20}\]"),
    re.compile(r"\d{1,2}:\d{2}:\d{2}[.,]\d{1,3}\s*-->"),
)

_SRT_INDEX_LINE = re.compile(r"^\s*\d+\s*$")
_ASS_PREFIX = re.compile(r"^\s*Dialogue:[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,")

# 解释器支持的指令；遇到不认识的指令直接报错，而不是猜结果
_SUPPORTED_OPS = {
    "module", "memory", "global", "func", "param", "result", "local",
    "block", "loop", "br", "br_if", "if", "then", "else", "end",
    "i32.const", "local.get", "local.set", "local.tee", "global.get", "global.set",
    "i32.add", "i32.sub", "i32.mul", "i32.and", "i32.or", "i32.shl", "i32.shr_u",
    "i32.eq", "i32.ne", "i32.eqz", "i32.lt_u", "i32.lt_s", "i32.le_u", "i32.gt_u",
    "i32.ge_u", "i32.load", "i32.load8_u", "i32.store", "i32.store8",
    "return", "call", "nop", "drop", "unreachable", "export", "type", "import",
}

_STRUCT_OPS = {"block", "loop", "if"}
_PURE_OPS = {"i32.add", "i32.sub", "i32.mul", "i32.and", "i32.or", "i32.shl", "i32.shr_u"}

# 单次调用的最大执行步数，防止错误的跳转让宿主线程卡死
_MAX_STEPS = 2_000_000

MASK32 = 0xFFFFFFFF


class WasmEngineError(RuntimeError):
    """WASM 模块缺失或指令超出支持范围。"""


def tokenize_wat(text: str) -> list:
    """
    把 .wat 文本切成 S 表达式词法单元。

    :param text: .wat 源码
    :return: 括号与原子组成的列表
    """
    tokens: list = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char in " \t\r\n":
            index += 1
            continue
        if text.startswith(";;", index):
            newline = text.find("\n", index)
            index = length if newline < 0 else newline + 1
            continue
        if char == "(":
            tokens.append("(")
            index += 1
            continue
        if char == ")":
            tokens.append(")")
            index += 1
            continue
        end = index
        while end < length and text[end] not in " \t\r\n()":
            end += 1
        tokens.append(text[index:end])
        index = end
    return tokens


def parse_wat(text: str) -> list:
    """
    把词法单元组装成嵌套列表。

    :param text: .wat 源码
    :return: 嵌套列表结构
    """
    root: list = []
    stack = [root]
    for token in tokenize_wat(text):
        if token == "(":
            branch: list = []
            stack[-1].append(branch)
            stack.append(branch)
        elif token == ")":
            if len(stack) == 1:
                raise WasmEngineError("WAT 结构不匹配：多余的右括号")
            stack.pop()
        else:
            stack[-1].append(token)
    if len(stack) != 1:
        raise WasmEngineError("WAT 结构不匹配：缺少右括号")
    return root


def _parse_i32(token: Any) -> int:
    """
    解析 i32 字面量（十进制或十六进制）。

    :param token: 字面量文本
    :return: 有符号整数
    """
    text = str(token).strip()
    value = int(text, 16) if text.lower().startswith("0x") else int(text)
    value &= MASK32
    return value - 0x100000000 if value & 0x80000000 else value


def _binary_op(opcode: str, left: int, right: int) -> int:
    """
    执行二元 i32 运算。

    :param opcode: 指令名
    :param left: 左操作数
    :param right: 右操作数
    :return: 运算结果
    """
    if opcode == "i32.add":
        return left + right
    if opcode == "i32.sub":
        return left - right
    if opcode == "i32.mul":
        return left * right
    if opcode == "i32.and":
        return left & right
    if opcode == "i32.or":
        return left | right
    if opcode == "i32.shl":
        return (left << (right & 0x1F)) & MASK32
    if opcode == "i32.shr_u":
        return (left & MASK32) >> (right & 0x1F)
    if opcode == "i32.eq":
        return 1 if left == right else 0
    if opcode == "i32.ne":
        return 1 if left != right else 0
    if opcode == "i32.lt_u":
        return 1 if (left & MASK32) < (right & MASK32) else 0
    if opcode == "i32.lt_s":
        return 1 if left < right else 0
    if opcode == "i32.le_u":
        return 1 if (left & MASK32) <= (right & MASK32) else 0
    if opcode == "i32.gt_u":
        return 1 if (left & MASK32) > (right & MASK32) else 0
    if opcode == "i32.ge_u":
        return 1 if (left & MASK32) >= (right & MASK32) else 0
    raise WasmEngineError(f"未知运算：{opcode}")


class _CompiledFunc:
    """把函数定义编译成扁平指令，结构指令直接生成带目标的跳转。"""

    def __init__(self, name: str, body: list) -> None:
        """
        解析函数定义。

        :param name: 函数名（导出名或 $name）
        :param body: 函数定义的 S 表达式
        """
        self.name = name
        self.params: list = []
        self.locals: list = []
        self.instructions: list = []
        # 结构栈：block/loop/if（按出现顺序），br 用相对深度索引
        self._blocks: list = []
        # 结构栈下标 → 循环体起始指令位置
        self._loop_starts: Dict[int, int] = {}
        # 结构栈下标 → 需要回填的结构末尾跳转
        self._breaks: Dict[int, list] = {}
        self._build(body)

    def _build(self, body: list) -> None:
        """
        展开函数体。

        :param body: 函数定义
        """
        for node in body[2:]:
            if not isinstance(node, list) or not node:
                continue
            head = str(node[0])
            if head in {"param", "local"}:
                self._register_variables(node, is_param=head == "param")
                continue
            if head in {"result", "type", "export", "import"}:
                continue
            if head in {"br", "br_if"}:
                # 顶层出现 br 时按函数返回处理，避免漏掉跳转
                self._emit(node)
                continue
            self._emit(node)

    def _register_variables(self, node: list, *, is_param: bool) -> None:
        """
        登记变量声明。

        :param node: param/local 节点
        :param is_param: 是否为参数
        """
        for item in node[1:]:
            if isinstance(item, list):
                for sub in item[1:]:
                    self._register_var(sub, is_param=is_param)
            elif str(item).startswith("$"):
                self._register_var(item, is_param=is_param)

    def _register_var(self, name: Any, *, is_param: bool) -> None:
        """
        登记单个变量名。

        :param name: 变量名
        :param is_param: 是否为参数
        """
        text = str(name).lstrip("$")
        if not text:
            return
        (self.params if is_param else self.locals).append(text)

    def _emit(self, node: Any) -> None:
        """
        递归展开一条指令。

        :param node: 指令节点
        """
        if not isinstance(node, list) or not node:
            raise WasmEngineError("WAT 指令结构非法")
        head = str(node[0])
        if head not in _SUPPORTED_OPS:
            raise WasmEngineError(f"WAT 指令不受支持：{head}")
        if head == "block":
            self._blocks.append("block")
            self._emit_children([item for item in node[1:] if isinstance(item, list)])
            self._blocks.pop()
            pending = self._breaks.pop(len(self._blocks), [])
            for position in pending:
                self.instructions[position][1] = len(self.instructions)
            return
        if head == "loop":
            self._blocks.append("loop")
            self._loop_starts[len(self._blocks) - 1] = len(self.instructions)
            self._emit_children([item for item in node[1:] if isinstance(item, list)])
            loop_start = self._loop_starts.pop(len(self._blocks) - 1)
            self._blocks.pop()
            pending = self._breaks.pop(len(self._blocks), [])
            for position in pending:
                self.instructions[position][1] = len(self.instructions)
            self.instructions.append(["jump", loop_start])
            return
        if head == "if":
            self._blocks.append("if")
            self._emit_if(node)
            self._blocks.pop()
            pending = self._breaks.pop(len(self._blocks), [])
            for position in pending:
                self.instructions[position][1] = len(self.instructions)
            return
        if head in {"br", "br_if"}:
            # 本模块用 br 1 跳出循环、br 0 回到循环开头（WebAssembly 相对深度语义）
            depth_text = ""
            for item in node[1:]:
                if isinstance(item, str) and item.isdigit():
                    depth_text = item
                    break
            if not depth_text:
                raise WasmEngineError("br 缺少相对深度")
            self._emit_break(int(depth_text), conditional=head == "br_if")
            return
        args = list(node[1:])
        if head == "br" or head == "return":
            self.instructions.append([head])
            return
        if head in _PURE_OPS:
            for arg in args:
                if isinstance(arg, list):
                    self._emit(arg)
            self.instructions.append([head, *[arg for arg in args if not isinstance(arg, list)]])
            return
        nested = [arg for arg in args if isinstance(arg, list)]
        if nested:
            for arg in nested:
                self._emit(arg)
            self.instructions.append([head, *[arg for arg in args if not isinstance(arg, list)]])
            return
        self.instructions.append([head, *args])

    def _emit_break(self, depth: int, *, conditional: bool) -> None:  # noqa: D401
        """
        生成跳出/回到循环的跳转。

        结构栈里 0 表示最内层；命中 loop 时跳回循环体开头，
        命中 block/if 时跳到该结构结束之后（由对应的结构在闭合时回填）。

        :param depth: 相对深度（0 = 最内层结构）
        :param conditional: 是否为条件跳转
        """
        if not self._blocks:
            raise WasmEngineError("br 出现在任何结构之外")
        index = len(self._blocks) - 1 - depth
        if index < 0:
            raise WasmEngineError("br 深度超出结构栈")
        kind = self._blocks[index]
        if kind == "loop":
            target = self._loop_starts.get(index)
            if target is None:
                raise WasmEngineError("循环起点缺失")
            self.instructions.append(["jump_if" if conditional else "jump", target])
            return
        position = len(self.instructions)
        self.instructions.append(["jump_if" if conditional else "jump", -1])
        self._breaks.setdefault(index, []).append(position)

    def _emit_if(self, node: list) -> None:
        """
        展开 if：条件为 0 跳到 else 或结构末尾。

        :param node: if 节点
        """
        condition: Optional[list] = None
        then_body: list = []
        else_body: list = []
        current = then_body
        for item in node[1:]:
            if not isinstance(item, list):
                continue
            key = str(item[0])
            if key == "then":
                current = then_body
                current.extend([child for child in item[1:] if isinstance(child, list)])
            elif key == "else":
                current = else_body
                current.extend([child for child in item[1:] if isinstance(child, list)])
            elif key == "br_if":
                current.append(item)
            elif condition is None:
                condition = item
            else:
                current.append(item)
        if condition is not None:
            self._emit(condition)
        jump_index = len(self.instructions)
        self.instructions.append(["if_jump_if", 0])
        self._emit_children(then_body)
        if else_body:
            end_jump = len(self.instructions)
            self.instructions.append(["jump", 0])
            self.instructions[jump_index] = ["if_jump_if", len(self.instructions)]
            self._emit_children(else_body)
            self.instructions[end_jump] = ["jump", len(self.instructions)]
        else:
            self.instructions[jump_index] = ["if_jump_if", len(self.instructions)]

    def _emit_children(self, children: list) -> None:
        """
        展开子节点列表。

        :param children: 子节点
        """
        for child in children:
            if isinstance(child, list):
                self._emit(child)


class _Interpreter:
    """WAT 子集解释器：标签化后的扁平指令 + 少量跳转。"""

    def __init__(self, root: list) -> None:
        """
        载入内存、全局变量与函数。

        :param root: parse_wat 的结果
        """
        if not root or not isinstance(root[0], list) or str(root[0][0]) != "module":
            raise WasmEngineError("不是合法的 WAT 模块")
        self.memories: Dict[str, bytearray] = {}
        self.functions: Dict[str, _CompiledFunc] = {}
        self.global_indexes: Dict[str, int] = {}
        self.global_initial: list = []
        for node in root[0][1:]:
            if not isinstance(node, list) or not node:
                continue
            head = str(node[0])
            if head == "memory":
                self._declare_memory(node)
            elif head == "global":
                self._declare_global(node)
            elif head == "func":
                self._declare_func(node)

    def _declare_memory(self, node: list) -> None:
        """
        分配内存页。

        :param node: memory 定义
        """
        name = "memory"
        pages = 1
        for item in node[1:]:
            if isinstance(item, str) and item.startswith("$"):
                name = item.lstrip("$")
            elif isinstance(item, str) and re.fullmatch(r"\d+", item):
                pages = int(item)
        self.memories[name] = bytearray(max(1, pages) * 65536)

    def _declare_global(self, node: list) -> None:
        """
        登记全局变量。

        :param node: global 定义
        """
        name = ""
        initial = 0
        for item in node[1:]:
            if isinstance(item, str) and item.startswith("$") and not name:
                name = item.lstrip("$")
            elif isinstance(item, list) and item and str(item[0]) == "i32.const":
                initial = _parse_i32(item[1])
        if name:
            self.global_indexes[name] = len(self.global_initial)
            self.global_initial.append(initial)

    def _declare_func(self, node: list) -> None:
        """
        登记函数。

        :param node: func 定义
        """
        name = ""
        for item in node[1:]:
            if isinstance(item, list) and item and str(item[0]) == "export":
                for sub in item[1:]:
                    text = str(sub).strip().strip('"')
                    if text:
                        name = text
                        break
            elif isinstance(item, str) and item.startswith("$") and not name:
                name = item.lstrip("$")
            if name:
                break
        if name:
            self.functions[name] = _CompiledFunc(name, node)

    def memory(self, name: str = "memory") -> bytearray:
        """
        取内存。

        :param name: 内存名
        :return: 字节串
        """
        if name not in self.memories:
            raise WasmEngineError(f"WAT 中不存在内存：{name}")
        return self.memories[name]

    def call(self, name: str, *args: int) -> int:
        """
        执行导出函数。

        :param name: 函数名
        :param args: 参数
        :return: 返回值
        """
        func = self.functions.get(name)
        if func is None:
            raise WasmEngineError(f"WAT 中不存在函数：{name}")
        if len(args) != len(func.params):
            raise WasmEngineError(f"调用 {name} 参数数量不符")
        stack = [int(value) for value in args]
        value = self._exec(
            func.instructions,
            stack,
            {param: arg for param, arg in zip(func.params, args)},
            list(self.global_initial),
            self.memory("memory"),
            0,
        )
        return int(value or 0)

    def _exec(self, instructions: list, stack: list, local_vars: Dict[str, int],
              globals_list: list, memory: bytearray, depth: int) -> Optional[int]:
        """
        执行指令序列。

        :param instructions: 扁平指令
        :param stack: 操作数栈
        :param local_vars: 局部变量
        :param globals_list: 全局变量
        :param memory: 线性内存
        :param depth: 调用深度
        :return: return 的值或 None
        """
        if depth > 32:
            raise WasmEngineError("调用深度超限")
        index = 0
        total = len(instructions)
        steps = 0
        while index < total:
            steps += 1
            if steps > _MAX_STEPS:
                raise WasmEngineError("解释执行步数超限")
            instruction = instructions[index]
            opcode = instruction[0]
            if opcode == "jump":
                index = int(instruction[1])
                continue
            if opcode in {"jump_if", "if_jump_if"}:
                if stack.pop() == 0:
                    index = int(instruction[1])
                else:
                    index += 1
                continue
            if opcode == "loop_exit_if":
                if stack.pop() != 0:
                    break
                index += 1
                continue
            if opcode == "i32.const":
                stack.append(_parse_i32(instruction[1]))
            elif opcode == "local.get":
                stack.append(int(local_vars.get(str(instruction[1]).lstrip("$"), 0)))
            elif opcode == "local.set":
                local_vars[str(instruction[1]).lstrip("$")] = stack.pop()
            elif opcode == "local.tee":
                local_vars[str(instruction[1]).lstrip("$")] = stack[-1]
            elif opcode == "global.get":
                stack.append(int(globals_list[self.global_indexes[str(instruction[1]).lstrip("$")]]))
            elif opcode == "global.set":
                globals_list[self.global_indexes[str(instruction[1]).lstrip("$")]] = stack.pop()
            elif opcode in {"i32.add", "i32.sub", "i32.mul", "i32.and", "i32.or", "i32.shl",
                            "i32.shr_u", "i32.eq", "i32.ne", "i32.lt_u", "i32.lt_s", "i32.le_u",
                            "i32.gt_u", "i32.ge_u"}:
                right = stack.pop()
                left = stack.pop()
                stack.append(_binary_op(opcode, left, right))
            elif opcode == "i32.eqz":
                stack.append(1 if stack.pop() == 0 else 0)
            elif opcode == "i32.load8_u":
                address = stack.pop()
                stack.append(memory[address] if 0 <= address < len(memory) else 0)
            elif opcode == "i32.load":
                address = stack.pop()
                chunk = bytes(memory[address:address + 4]) if address >= 0 else b""
                stack.append(int.from_bytes(chunk.ljust(4, b"\x00"), "little"))
            elif opcode == "i32.store":
                value = stack.pop()
                address = stack.pop()
                if 0 <= address <= len(memory) - 4:
                    memory[address:address + 4] = int(value & MASK32).to_bytes(4, "little")
            elif opcode == "i32.store8":
                value = stack.pop()
                address = stack.pop()
                if 0 <= address < len(memory):
                    memory[address] = value & 0xFF
            elif opcode == "drop":
                if stack:
                    stack.pop()
            elif opcode == "nop":
                pass
            elif opcode == "unreachable":
                raise WasmEngineError("执行到 unreachable")
            elif opcode == "return":
                return stack[-1] if stack else 0
            elif opcode == "call":
                callee_name = str(instruction[1]).lstrip("$")
                callee = self.functions.get(callee_name)
                if callee is None:
                    raise WasmEngineError(f"调用了不存在的函数：{callee_name}")
                wanted = len(callee.params)
                if len(stack) < wanted:
                    raise WasmEngineError(f"调用 {callee_name} 缺少参数")
                callee_args = [stack.pop() for _ in range(wanted)]
                callee_args.reverse()
                value = self._exec(
                    callee.instructions,
                    list(callee_args),
                    {param: arg for param, arg in zip(callee.params, callee_args)},
                    globals_list,
                    memory,
                    depth + 1,
                )
                stack.append(int(value or 0))
            else:
                raise WasmEngineError(f"不支持的指令：{opcode}")
            index += 1
        return None


def decode_subtitle_text(raw: bytes) -> str:
    """
    解码字幕字节（兼容 BOM、UTF-16、GBK 等常见编码）。

    :param raw: 原始字节
    :return: 文本
    """
    if not raw:
        return ""
    for encoding in ("utf-8-sig", "utf-16", "gb18030", "big5"):
        try:
            return raw.decode(encoding)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


def clean_subtitle_text(text: str) -> str:
    """
    去掉样式标记、时间轴与序号行，只保留台词文本。

    :param text: 字幕文本
    :return: 清洗后的文本
    """
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or _SRT_INDEX_LINE.match(stripped):
            continue
        if "-->" in stripped:
            continue
        if stripped.upper().startswith(("WEBVTT", "NOTE")):
            continue
        stripped = _ASS_PREFIX.sub("", stripped)
        for pattern in _TAG_PATTERNS:
            stripped = pattern.sub(" ", stripped)
        lines.append(stripped)
    return "\n".join(lines)


def _strip_sdh(text: str) -> str:
    """
    去掉 SDH 描述音轨标注，例如 [door slams]、[敲門聲]、♪ 音乐 ♪，避免干扰语言判定。

    :param text: 字幕文本
    :return: 去除后方括号内容与音乐符号的文本
    """
    text = re.sub(r"\[[^\]\n]{0,60}\]", " ", text)
    return text.replace("♪", " ")


def _chinese_line_ratio(text: str) -> float:
    """
    统计「中文台词行」在非空行中的占比，用于识别被英文行稀释的双语字幕。

    判据：该行汉字数大于 0，且汉字数不少于假名数（借汉字书写的日文行不算中文台词）。

    :param text: 已清洗、已去除 SDH 标注的字幕文本
    :return: 中文台词行占比；没有非空行时为 0.0
    """
    chinese_lines = 0
    total_lines = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        total_lines += 1
        han = kana = 0
        for char in stripped:
            code = ord(char)
            if 0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF or 0xF900 <= code <= 0xFAFF:
                han += 1
            elif 0x3040 <= code <= 0x30FF or 0x31F0 <= code <= 0x31FF:
                kana += 1
        if han > 0 and han >= kana:
            chinese_lines += 1
    if not total_lines:
        return 0.0
    return chinese_lines / total_lines


def _python_stats(text: str) -> Dict[str, int]:
    """
    纯 Python 的字符统计（与 WASM 模块口径一致，作为回退）。

    :param text: 已清洗文本
    :return: 统计结果
    """
    han = kana = hangul = latin = tag_like = ascii_count = lines = printable = 0
    for char in text:
        code = ord(char)
        if code < 0x80:
            ascii_count += 1
            printable += 1
            if char == "\n":
                lines += 1
            elif char in "{}":
                tag_like += 1
            elif char.isalpha():
                latin += 1
            continue
        printable += 1
        if 0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF or 0xF900 <= code <= 0xFAFF \
                or 0x20000 <= code <= 0x3134F or code == 0x3007:
            han += 1
        elif 0x3040 <= code <= 0x30FF or 0x31F0 <= code <= 0x31FF:
            kana += 1
        elif 0xAC00 <= code <= 0xD7AF or 0x1100 <= code <= 0x11FF or 0x3130 <= code <= 0x318F:
            hangul += 1
    return {
        "han": han, "kana": kana, "hangul": hangul, "latin": latin, "tag_like": tag_like,
        "ascii": ascii_count, "lines": lines, "sample": len(text.encode("utf-8")),
        "printable": printable,
    }


class ChineseDetector:
    """中文字幕判定：WASM 统计 + 比例阈值。"""

    def __init__(self, wat_path: Optional[Path] = None) -> None:
        """
        载入内置 WASM 模块。

        :param wat_path: 可选 .wat 路径，默认插件内 wasm/chinese_detect.wat
        """
        self._engine: Optional[_Interpreter] = None
        self._error = ""
        path = wat_path or (Path(__file__).resolve().parent / "wasm" / WAT_FILE_NAME)
        try:
            self._engine = _Interpreter(parse_wat(path.read_text(encoding="utf-8")))
        except Exception as err:
            self._error = f"{type(err).__name__}: {err}"

    @property
    def status(self) -> Dict[str, str]:
        """
        引擎状态。

        :return: 含 state 与 message 的字典
        """
        if self._engine is not None:
            return {"state": "wasm", "message": f"WASM 模块就绪（v{ENGINE_VERSION}）"}
        return {"state": "python", "message": f"WASM 不可用，使用 Python 统计：{self._error}"}

    def stats(self, text: str) -> Dict[str, int]:
        """
        统计清洗后文本的字符类别。

        :param text: 已清洗文本
        :return: 统计字典，异常时回落到 Python 实现
        """
        if self._engine is None:
            return _python_stats(text)
        try:
            memory = self._engine.memory("memory")
            payload = text.encode("utf-8", errors="ignore")[: 512 * 1024]
            offset = 256
            if offset + len(payload) + 64 > len(memory):
                payload = payload[: len(memory) - offset - 64]
            memory[offset:offset + len(payload)] = payload
            self._engine.call("analyze", offset, len(payload), 0)
            return {
                field: int.from_bytes(bytes(memory[index * 4:index * 4 + 4]), "little", signed=True)
                for index, field in enumerate(STAT_FIELDS)
            }
        except Exception as err:
            self._error = f"{type(err).__name__}: {err}"
            self._engine = None
            return _python_stats(text)

    def classify(self, raw: bytes, *, min_han_ratio: float = 0.15,
                 min_chinese_line_ratio: float = 0.4,
                 min_han_count: int = 300) -> Dict[str, Any]:
        """
        判定字幕语言。

        判定顺序：
        1. 汉字占比达标；
        2. 中文台词行占比达标（双语字幕中英文各占一半时用）；
        3. 汉字绝对数达标（长片字幕里中文只占一小块，却是全片的中文字幕）。

        后两条是为双语字幕准备的：中英双语时汉字占比会被英文行稀释，
        以日文或其它原文为底、中文只占一部分的长片也会被稀释，只看比例都会误判。

        :param raw: 字幕原始字节
        :param min_han_ratio: 判定中文所需的最低汉字占比
        :param min_chinese_line_ratio: 中文台词行占比达到该值即视为中文字幕
        :param min_han_count: 汉字绝对数达到该值即视为中文字幕
        :return: 含 language / is_chinese / 比例 的结论
        """
        text = _strip_sdh(clean_subtitle_text(decode_subtitle_text(raw)))
        stats = self.stats(text)
        printable = max(int(stats.get("printable") or 0), 1)
        han_ratio = stats.get("han", 0) / printable
        kana_ratio = stats.get("kana", 0) / printable
        hangul_ratio = stats.get("hangul", 0) / printable
        latin_ratio = stats.get("latin", 0) / printable
        chinese_line_ratio = _chinese_line_ratio(text)
        han = int(stats.get("han", 0) or 0)
        language = "unknown"
        if han >= 8 and han_ratio >= min_han_ratio and kana_ratio < 0.1 and hangul_ratio < 0.1:
            language = "zh"
        elif (han >= 8 and kana_ratio < 0.1 and hangul_ratio < 0.05
              and chinese_line_ratio >= min_chinese_line_ratio):
            # 兜底：双语字幕里中英文各占一半，按字符比例过不了，但中文行足够多
            language = "zh"
        elif han >= min_han_count and kana_ratio < 0.05 and hangul_ratio < 0.02:
            # 兜底：长片字幕里中文只占一小部分（其余是英文注释或日文原文），
            # 但几百个汉字已经足够说明这是中文字幕。假名/韩文占比必须极低，
            # 否则「日文原文 + 中文翻译」的双语字幕会被误认成中文。
            language = "zh"
        elif stats.get("kana", 0) >= 4 and kana_ratio >= 0.05:
            language = "ja"
        elif stats.get("hangul", 0) >= 4 and hangul_ratio >= 0.05:
            language = "ko"
        elif latin_ratio >= 0.2:
            language = "en"
        return {
            "language": language,
            "is_chinese": language == "zh",
            "han_ratio": round(han_ratio, 4),
            "kana_ratio": round(kana_ratio, 4),
            "hangul_ratio": round(hangul_ratio, 4),
            "latin_ratio": round(latin_ratio, 4),
            "chinese_line_ratio": round(chinese_line_ratio, 4),
            "han_count": han,
            "stats": stats,
        }
