/*
 * 中文字幕判定 WASM 模块（C 源码，编译为 wat 的等价实现见 chinese_detect.wat）。
 *
 * 输入：一段已解码的 UTF-8 字幕文本（无需清洗，模块内部只按字节与码点统计）
 * 输出：按以下 int32 结构依次写入 out_off 指向的内存：
 *   0  han      —— 汉字码点数量（CJK 统一表意文字及其扩展、兼容区）
 *   1  kana     —— 日文假名数量
 *   2  hangul   —— 韩文音节/字母数量
 *   3  latin    —— 拉丁字母数量
 *   4  tag_like —— 形如 {\an8}、{\pos(...)} 的样式标记数量（粗筛，仅统计成对的 {...}）
 *   5  ascii    —— ASCII 字节数量
 *   6  lines    —— 换行数量
 *   7  sample   —— 参与统计的字节数
 *   8  printable —— 可打印（含中日韩）字节数量
 *
 * 编译命令（本仓库不提交二进制，运行时由宿主按需编译或直接使用 .wat 解释器）：
 *   clang --target=wasm32 -O2 -nostdlib -Wl,--no-entry -Wl,--export=analyze \
 *         -o chinese_detect.wasm chinese_detect.c
 */

#define EXPORT __attribute__((visibility("default")))

/* 读取 UTF-8 码点，返回码点值，*next 指向下一个字节偏移 */
static int utf8_next(const unsigned char *buf, int offset, int length, int *next) {
    unsigned char b0 = buf[offset];
    int cp = 0;
    int size = 1;
    if (b0 < 0x80) {
        cp = b0;
    } else if ((b0 & 0xE0) == 0xC0 && offset + 1 < length) {
        cp = ((b0 & 0x1F) << 6) | (buf[offset + 1] & 0x3F);
        size = 2;
    } else if ((b0 & 0xF0) == 0xE0 && offset + 2 < length) {
        cp = ((b0 & 0x0F) << 12) | ((buf[offset + 1] & 0x3F) << 6) | (buf[offset + 2] & 0x3F);
        size = 3;
    } else if ((b0 & 0xF8) == 0xF0 && offset + 3 < length) {
        cp = ((b0 & 0x07) << 18) | ((buf[offset + 1] & 0x3F) << 12)
             | ((buf[offset + 2] & 0x3F) << 6) | (buf[offset + 3] & 0x3F);
        size = 4;
    } else {
        cp = 0xFFFD;
        size = 1;
    }
    *next = offset + size;
    return cp;
}

EXPORT int analyze(const unsigned char *buf, int length, int *out) {
    int han = 0, kana = 0, hangul = 0, latin = 0, tag_like = 0, ascii = 0, lines = 0;
    int in_tag = 0, printable = 0;
    int i = 0;
    while (i < length) {
        int next = i + 1;
        int cp = utf8_next(buf, i, length, &next);
        int width = next - i;
        unsigned char b0 = buf[i];
        if (b0 < 0x80) {
            ascii += width;
            printable += 1;
            if (cp == '\n') {
                lines += 1;
            }
            if (cp == '{') {
                in_tag = 1;
            } else if (cp == '}' && in_tag) {
                in_tag = 0;
                tag_like += 1;
            } else if (!in_tag && ((cp >= 'A' && cp <= 'Z') || (cp >= 'a' && cp <= 'z'))) {
                latin += 1;
            }
        } else {
            printable += 1;
            if ((cp >= 0x4E00 && cp <= 0x9FFF) || (cp >= 0x3400 && cp <= 0x4DBF)
                || (cp >= 0xF900 && cp <= 0xFAFF) || (cp >= 0x20000 && cp <= 0x3134F)
                || cp == 0x3007) {
                han += 1;
            } else if ((cp >= 0x3040 && cp <= 0x30FF) || (cp >= 0x31F0 && cp <= 0x31FF)) {
                kana += 1;
            } else if ((cp >= 0xAC00 && cp <= 0xD7AF) || (cp >= 0x1100 && cp <= 0x11FF)
                       || (cp >= 0x3130 && cp <= 0x318F)) {
                hangul += 1;
            }
        }
        i = next;
    }
    out[0] = han;
    out[1] = kana;
    out[2] = hangul;
    out[3] = latin;
    out[4] = tag_like;
    out[5] = ascii;
    out[6] = lines;
    out[7] = length;
    out[8] = printable;
    return 9;
}
