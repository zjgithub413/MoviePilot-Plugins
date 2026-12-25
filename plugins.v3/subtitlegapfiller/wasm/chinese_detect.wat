(module
  ;; 中文字幕判定模块：与 wasm/chinese_detect.c 等价，没有 C 工具链时在宿主中解释执行。
  ;; 约定：memory 0 = 输入缓冲区 / 统计输出区；memory 1 = 可选统计表（本模块未使用）。
  (memory (export "memory") 1)
  (memory (export "stats") 1)

  ;; 统计一段 UTF-8 文本
  ;; 参数：$buf 起始偏移、$length 字节数、$out 输出偏移（9 个 i32 依次写入）
  ;; 返回：写入的 i32 个数，固定为 9
  (func (export "analyze") (param $buf i32) (param $length i32) (param $out i32) (result i32)
    (local $i i32)
    (local $b0 i32)
    (local $cp i32)
    (local $size i32)
    (local $han i32)
    (local $kana i32)
    (local $hangul i32)
    (local $latin i32)
    (local $tag i32)
    (local $ascii i32)
    (local $lines i32)
    (local $printable i32)
    (local $in_tag i32)

    (local.set $i (i32.const 0))
    (local.set $han (i32.const 0))
    (local.set $kana (i32.const 0))
    (local.set $hangul (i32.const 0))
    (local.set $latin (i32.const 0))
    (local.set $tag (i32.const 0))
    (local.set $ascii (i32.const 0))
    (local.set $lines (i32.const 0))
    (local.set $printable (i32.const 0))
    (local.set $in_tag (i32.const 0))

    (block 
      (loop 
        (if (i32.ge_u (local.get $i) (local.get $length)) (then (br 1)))
        (local.set $b0 (i32.load8_u (i32.add (local.get $buf) (local.get $i))))
        (local.set $size (i32.const 1))
        (if (i32.lt_u (local.get $b0) (i32.const 128))
          (then
            (local.set $cp (local.get $b0))
            (local.set $ascii (i32.add (local.get $ascii) (i32.const 1)))
            (local.set $printable (i32.add (local.get $printable) (i32.const 1)))
            (if (i32.eq (local.get $cp) (i32.const 10))
              (then (local.set $lines (i32.add (local.get $lines) (i32.const 1)))))
            (if (i32.eq (local.get $cp) (i32.const 123))
              (then (local.set $in_tag (i32.const 1))))
            (if (i32.eq (local.get $cp) (i32.const 125))
              (then
                (if (local.get $in_tag)
                  (then
                    (local.set $in_tag (i32.const 0))
                    (local.set $tag (i32.add (local.get $tag) (i32.const 1)))))))
            (if (i32.eqz (local.get $in_tag))
              (then
                (if (i32.and (i32.ge_u (local.get $cp) (i32.const 65)) (i32.le_u (local.get $cp) (i32.const 90)))
                  (then (local.set $latin (i32.add (local.get $latin) (i32.const 1)))))
                (if (i32.and (i32.ge_u (local.get $cp) (i32.const 97)) (i32.le_u (local.get $cp) (i32.const 122)))
                  (then (local.set $latin (i32.add (local.get $latin) (i32.const 1))))))))
          (else
            (if (i32.and (i32.eq (i32.and (local.get $b0) (i32.const 224)) (i32.const 192))
                         (i32.lt_u (i32.add (local.get $i) (i32.const 1)) (local.get $length)))
              (then
                (local.set $size (i32.const 2))
                (local.set $cp
                  (i32.or
                    (i32.shl (i32.and (local.get $b0) (i32.const 31)) (i32.const 6))
                    (i32.and (i32.load8_u (i32.add (local.get $buf) (i32.add (local.get $i) (i32.const 1)))) (i32.const 63)))))
              (else
                (if (i32.and (i32.eq (i32.and (local.get $b0) (i32.const 240)) (i32.const 224))
                             (i32.lt_u (i32.add (local.get $i) (i32.const 2)) (local.get $length)))
                  (then
                    (local.set $size (i32.const 3))
                    (local.set $cp
                      (i32.or
                        (i32.or
                          (i32.shl (i32.and (local.get $b0) (i32.const 15)) (i32.const 12))
                          (i32.shl (i32.and (i32.load8_u (i32.add (local.get $buf) (i32.add (local.get $i) (i32.const 1)))) (i32.const 63)) (i32.const 6)))
                        (i32.and (i32.load8_u (i32.add (local.get $buf) (i32.add (local.get $i) (i32.const 2)))) (i32.const 63)))))
                  (else
                    (if (i32.and (i32.eq (i32.and (local.get $b0) (i32.const 248)) (i32.const 240))
                                 (i32.lt_u (i32.add (local.get $i) (i32.const 3)) (local.get $length)))
                      (then
                        (local.set $size (i32.const 4))
                        (local.set $cp
                          (i32.or
                            (i32.or
                              (i32.shl (i32.and (local.get $b0) (i32.const 7)) (i32.const 18))
                              (i32.shl (i32.and (i32.load8_u (i32.add (local.get $buf) (i32.add (local.get $i) (i32.const 1)))) (i32.const 63)) (i32.const 12)))
                            (i32.or
                              (i32.shl (i32.and (i32.load8_u (i32.add (local.get $buf) (i32.add (local.get $i) (i32.const 2)))) (i32.const 63)) (i32.const 6))
                              (i32.and (i32.load8_u (i32.add (local.get $buf) (i32.add (local.get $i) (i32.const 3)))) (i32.const 63))))))
                      (else
                        (local.set $size (i32.const 1))
                        (local.set $cp (i32.const 65533))))))))
            (local.set $printable (i32.add (local.get $printable) (i32.const 1)))
            ;; 汉字：CJK 统一表意文字、扩展 A、兼容表意文字、扩展 B~F 区间以及 3007
            (if
              (i32.or
                (i32.or
                  (i32.and (i32.ge_u (local.get $cp) (i32.const 19968)) (i32.le_u (local.get $cp) (i32.const 40959)))
                  (i32.and (i32.ge_u (local.get $cp) (i32.const 13312)) (i32.le_u (local.get $cp) (i32.const 19903))))
                (i32.or
                  (i32.or
                    (i32.and (i32.ge_u (local.get $cp) (i32.const 63744)) (i32.le_u (local.get $cp) (i32.const 64255)))
                    (i32.and (i32.ge_u (local.get $cp) (i32.const 131072)) (i32.le_u (local.get $cp) (i32.const 201315))))
                  (i32.eq (local.get $cp) (i32.const 12295))))
              (then (local.set $han (i32.add (local.get $han) (i32.const 1)))))
            ;; 假名
            (if
              (i32.or
                (i32.and (i32.ge_u (local.get $cp) (i32.const 12352)) (i32.le_u (local.get $cp) (i32.const 12543)))
                (i32.and (i32.ge_u (local.get $cp) (i32.const 12784)) (i32.le_u (local.get $cp) (i32.const 12799))))
              (then (local.set $kana (i32.add (local.get $kana) (i32.const 1)))))
            ;; 韩文
            (if
              (i32.or
                (i32.or
                  (i32.and (i32.ge_u (local.get $cp) (i32.const 44032)) (i32.le_u (local.get $cp) (i32.const 55215)))
                  (i32.and (i32.ge_u (local.get $cp) (i32.const 4352)) (i32.le_u (local.get $cp) (i32.const 4607))))
                (i32.and (i32.ge_u (local.get $cp) (i32.const 12592)) (i32.le_u (local.get $cp) (i32.const 12687))))
              (then (local.set $hangul (i32.add (local.get $hangul) (i32.const 1)))))))
        (local.set $i (i32.add (local.get $i) (local.get $size)))
        (br 0)))

    (i32.store (local.get $out) (local.get $han))
    (i32.store (i32.add (local.get $out) (i32.const 4)) (local.get $kana))
    (i32.store (i32.add (local.get $out) (i32.const 8)) (local.get $hangul))
    (i32.store (i32.add (local.get $out) (i32.const 12)) (local.get $latin))
    (i32.store (i32.add (local.get $out) (i32.const 16)) (local.get $tag))
    (i32.store (i32.add (local.get $out) (i32.const 20)) (local.get $ascii))
    (i32.store (i32.add (local.get $out) (i32.const 24)) (local.get $lines))
    (i32.store (i32.add (local.get $out) (i32.const 28)) (local.get $length))
    (i32.store (i32.add (local.get $out) (i32.const 32)) (local.get $printable))
    (i32.const 9)))
