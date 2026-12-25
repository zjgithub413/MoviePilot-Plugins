import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, s as setApi, l as loadOptions, a as loadMkvToolnix, i as installMkvToolnix } from './api-ZcQOWnDZ.js';

const {resolveComponent:_resolveComponent,createVNode:_createVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,toDisplayString:_toDisplayString,createElementBlock:_createElementBlock,Fragment:_Fragment,renderList:_renderList} = await importShared('vue');


const _hoisted_1 = { class: "cron-wrap" };
const _hoisted_2 = {
  class: "d-flex align-center flex-wrap",
  style: {"gap":"8px"}
};
const _hoisted_3 = {
  key: 0,
  class: "text-caption text-medium-emphasis mt-2"
};
const _hoisted_4 = {
  key: 1,
  class: "text-caption mt-2"
};
const _hoisted_5 = { class: "mt-1 text-medium-emphasis" };
const _hoisted_6 = {
  key: 0,
  class: "text-warning mt-1"
};
const _hoisted_7 = {
  class: "d-flex flex-wrap align-center mt-2",
  style: {"gap":"8px"}
};
const _hoisted_8 = { class: "text-caption" };

const {computed,onMounted,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: {
    type: Object,
    default: () => ({}),
  },
  api: {
    type: Object,
    default: null,
  },
},
  emits: ['apply', 'save', 'close'],
  setup(__props, { emit: __emit }) {

const props = __props;

// apply = 只应用映射组（不关闭设置）；save = 保存整份设置（保存后关闭）
const emit = __emit;

const ruleGroups = ref([]);
const libraries = ref([]);
const loadError = ref('');
const cronOpen = ref(false);

// MKVToolNix 状态与安装
const mkvtoolnix = ref({ available: false, installed: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '', hint: '', hint: '' });
const mkvtoolnixLoading = ref(false);
const mkvtoolnixMessage = ref('');

// 读取 MKVToolNix 状态（版本、路径、是否就绪）
async function refreshMkvToolnix() {
  try {
    const data = await loadMkvToolnix();
    if (data && data.success !== false) mkvtoolnix.value = { ...mkvtoolnix.value, ...data };
  } catch (err) {
    mkvtoolnixMessage.value = '读取 MKVToolNix 状态失败：' + (err && err.message ? err.message : err);
  }
}

// 安装 MKVToolNix：online 走代理下载官方 AppImage，offline 解包安装目录里的包
async function doInstallMkvToolnix(mode) {
  mkvtoolnixLoading.value = true;
  mkvtoolnixMessage.value = mode === 'offline' ? '正在解包离线包…' : '正在下载安装（走 MoviePilot 代理），请稍候…';
  try {
    const data = await installMkvToolnix(mode, form.value.mkvtoolnix_dir);
    if (data && data.status) mkvtoolnix.value = { ...mkvtoolnix.value, ...data.status };
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '完成';
    if (data && data.success) await refreshMkvToolnix();
  } catch (err) {
    mkvtoolnixMessage.value = '安装失败：' + (err && err.message ? err.message : err);
  } finally {
    mkvtoolnixLoading.value = false;
  }
}

// 从宿主读取优先级规则组与媒体库目录，宿主配置变化后重新打开页面即可刷新。
async function loadOptions$1() {
  try {
    const data = await loadOptions();
    ruleGroups.value = (data && data.rule_groups) || [];
    libraries.value = (data && data.libraries) || [];
    if (!ruleGroups.value.length) {
      loadError.value = '没有读取到优先级规则组，请先在“设定-优先级规则组”中创建规则组';
    }
  } catch (err) {
    loadError.value = '读取规则组与媒体库目录失败：' + (err && err.message ? err.message : err);
  }
}

const form = ref({
  enabled: false,
  onlyonce: false,
  notify: false,
  realtime: false,
  show_sidebar_nav: false,
  read_remux_records: true,
  clean_orphan_nfo: false,
  enable_mkvtoolnix: true,
  mkvtoolnix_dir: '/config/tools/mkvtoolnix',
  clean_mode: 'auto',
  delete_loser_torrent: false,
  delete_winner_source: false,
  cron: '0 3 * * *',
  mappings: [],
  exclude_paths: '',
});

// 检查周期：宿主全局注册的 VCronVuetify 需要 5 段表达式，这里做 6 段（秒）与 5 段的兼容转换。
const cronParts = computed(() => String(form.value.cron || '').trim().split(/\s+/).filter(Boolean));

const cronValue5 = computed(() => {
  const parts = cronParts.value;
  if (parts.length === 6) return parts.slice(1).join(' ')
  if (parts.length === 5) return parts.join(' ')
  return '0 3 * * *'
});

const cronText = computed(() => cronValue5.value);

const cronLocale = {
  '*': { day: { value: { text: '{{value.alt}}号' }, range: { text: '{{start.alt}}号-{{end.alt}}号' } },
        dayOfWeek: { empty: { text: '一周的每一天' } }, hour: { empty: { text: '每小时' } },
        minute: { empty: { text: '每分钟' } } },
  week: { text: '周' },
  'q-minute': { text: '分钟' },
  'q-hour': { text: '小时' },
};

// 接收可视化选择器的结果，统一保存为“分 时 日 月 周”。
function onCronChange(value) {
  const next = String(value || '').trim();
  if (next) form.value.cron = next;
}

// 深拷贝配置，避免直接修改宿主传入的对象。
function cloneConfig(source) {
  if (!source || typeof source !== 'object') return {}
  return JSON.parse(JSON.stringify(source))
}

// 按当前下拉选项生成映射组，保留已有选择。
function generateMappings() {
  const known = {}
  ;(form.value.mappings || []).forEach(row => {
    if (row && row.media_directory) known[row.media_directory] = row;
  });
  const fallback = ruleGroups.value.length ? ruleGroups.value[0].value : '';
  form.value.mappings = libraries.value.map(library => {
    const hit = known[library.value];
    return {
      enabled: true,
      rule_group: hit ? hit.rule_group : fallback,
      media_directory: library.value,
    }
  });
}

// 新增一条空白映射组。
function addMapping() {
  form.value.mappings = [
    ...(form.value.mappings || []),
    { enabled: true, rule_group: ruleGroups.value.length ? ruleGroups.value[0].value : '', media_directory: '' },
  ];
}

// 删除指定映射组。
function removeMapping(index) {
  const rows = [...(form.value.mappings || [])];
  rows.splice(index, 1);
  form.value.mappings = rows;
}

// 仅应用映射组：提交后保持设置面板打开。
function applyMappings() {
  emit('apply', cloneConfig(form.value));
}

// 保存整份插件设置：提交后由宿主关闭设置面板。
function saveAllSettings() {
  emit('save', cloneConfig(form.value));
}

const mappingCount = computed(() => (form.value.mappings || []).length);

onMounted(() => {
  setApi(props.api);
  form.value = Object.assign(form.value, cloneConfig(props.initialConfig));
  if (!Array.isArray(form.value.mappings)) form.value.mappings = [];
  loadOptions$1();
  refreshMkvToolnix();
});

return (_ctx, _cache) => {
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VCol = _resolveComponent("VCol");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VCronVuetify = _resolveComponent("VCronVuetify");
  const _component_VCardText = _resolveComponent("VCardText");
  const _component_VCard = _resolveComponent("VCard");
  const _component_VExpandTransition = _resolveComponent("VExpandTransition");
  const _component_VRow = _resolveComponent("VRow");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VSpacer = _resolveComponent("VSpacer");
  const _component_VChip = _resolveComponent("VChip");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VExpansionPanelTitle = _resolveComponent("VExpansionPanelTitle");
  const _component_VExpansionPanelText = _resolveComponent("VExpansionPanelText");
  const _component_VExpansionPanel = _resolveComponent("VExpansionPanel");
  const _component_VExpansionPanels = _resolveComponent("VExpansionPanels");
  const _component_VCardTitle = _resolveComponent("VCardTitle");
  const _component_VTextarea = _resolveComponent("VTextarea");
  const _component_VForm = _resolveComponent("VForm");

  return (_openBlock(), _createBlock(_component_VForm, { class: "mdl-config" }, {
    default: _withCtx(() => [
      _createVNode(_component_VRow, null, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.enabled,
                "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((form.value.enabled) = $event)),
                label: "启用插件",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.onlyonce,
                "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((form.value.onlyonce) = $event)),
                label: "立即运行一次",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.notify,
                "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((form.value.notify) = $event)),
                label: "发送通知",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.realtime,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((form.value.realtime) = $event)),
                label: "实时监控新入库电影",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createElementVNode("div", _hoisted_1, [
                _createVNode(_component_VTextField, {
                  "model-value": cronText.value,
                  label: "检查周期",
                  readonly: "",
                  density: "comfortable",
                  "hide-details": "",
                  "append-inner-icon": "mdi-clock-outline",
                  "onClick:control": _cache[4] || (_cache[4] = $event => (cronOpen.value = !cronOpen.value)),
                  "onClick:appendInner": _cache[5] || (_cache[5] = $event => (cronOpen.value = !cronOpen.value))
                }, null, 8, ["model-value"]),
                _createVNode(_component_VExpandTransition, null, {
                  default: _withCtx(() => [
                    (cronOpen.value)
                      ? (_openBlock(), _createBlock(_component_VCard, {
                          key: 0,
                          variant: "tonal",
                          class: "mt-2 cron-panel"
                        }, {
                          default: _withCtx(() => [
                            _createVNode(_component_VCardText, { class: "pa-2" }, {
                              default: _withCtx(() => [
                                _createVNode(_component_VCronVuetify, {
                                  "model-value": cronValue5.value,
                                  "custom-locale": cronLocale,
                                  locale: "zh-cn",
                                  "onUpdate:modelValue": onCronChange
                                }, null, 8, ["model-value"])
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        }))
                      : _createCommentVNode("", true)
                  ]),
                  _: 1
                })
              ])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VRow, { class: "mt-2" }, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSelect, {
                modelValue: form.value.clean_mode,
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((form.value.clean_mode) = $event)),
                label: "清理模式",
                items: [
            { title: '自动清理（扫描后直接删除低优先级版本）', value: 'auto' },
            { title: '手动清理（在详情页确认后点击清理）', value: 'manual' },
          ],
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.show_sidebar_nav,
                "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((form.value.show_sidebar_nav) = $event)),
                label: "在侧边栏“整理”下显示插件入口",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "2"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.delete_loser_torrent,
                "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((form.value.delete_loser_torrent) = $event)),
                label: "清理淘汰版本源文件",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "2"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.delete_winner_source,
                "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((form.value.delete_winner_source) = $event)),
                label: "清理保留版本源文件",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VRow, { class: "mt-2" }, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, { cols: "12" }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.read_remux_records,
                "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((form.value.read_remux_records) = $event)),
                label: "读取原盘转封装插件（BDmvRemuxer）的记录",
                density: "comfortable",
                "hide-details": ""
              }, null, 8, ["modelValue"]),
              _cache[17] || (_cache[17] = _createElementVNode("div", { class: "text-caption text-medium-emphasis ml-1 mt-1" }, [
                _createTextVNode(" 开启后读取「原盘转封装」插件已完成任务的记录，用于两件事："),
                _createElementVNode("br"),
                _createTextVNode(" 1. 补全该版本的实际规格——杜比视界 Profile、HDR 范围、最佳音轨、时长，这些信息目录名和下载记录里常常没有；"),
                _createElementVNode("br"),
                _createTextVNode(" 2. 把它转封装产出的成品 MKV 排除在重复比对之外：这个文件是原盘的直拷产物， 与原盘规格同源，原盘的去留由转封装插件自己决定，本插件不再判它重复，也不抢先清理源盘。"),
                _createElementVNode("br"),
                _createTextVNode(" 关闭或未安装该插件时本插件照常工作，只是上面两项信息缺失：判定改用下载/整理记录与实测探测。 每次成功读取后会在本地保存一份记录快照，对方插件临时不可用时自动改用快照。 ")
              ], -1))
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VRow, { class: "mt-1" }, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, { cols: "12" }, {
            default: _withCtx(() => [
              _createVNode(_component_VCard, {
                variant: "tonal",
                class: "pa-3"
              }, {
                default: _withCtx(() => [
                  _createElementVNode("div", _hoisted_2, [
                    _createVNode(_component_VSwitch, {
                      modelValue: form.value.enable_mkvtoolnix,
                      "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((form.value.enable_mkvtoolnix) = $event)),
                      label: "启用 MKVToolNix（可选）",
                      density: "compact",
                      "hide-details": "",
                      inset: ""
                    }, null, 8, ["modelValue"]),
                    _createVNode(_component_VSpacer),
                    (form.value.enable_mkvtoolnix)
                      ? (_openBlock(), _createBlock(_component_VChip, {
                          key: 0,
                          size: "small",
                          color: mkvtoolnix.value.available ? 'success' : 'warning',
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(mkvtoolnix.value.available ? '已就绪' : '未安装'), 1)
                          ]),
                          _: 1
                        }, 8, ["color"]))
                      : (_openBlock(), _createBlock(_component_VChip, {
                          key: 1,
                          size: "small",
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [...(_cache[18] || (_cache[18] = [
                            _createTextVNode("仅用 ffprobe", -1)
                          ]))]),
                          _: 1
                        }))
                  ]),
                  (!form.value.enable_mkvtoolnix)
                    ? (_openBlock(), _createElementBlock("div", _hoisted_3, [...(_cache[19] || (_cache[19] = [
                        _createTextVNode(" 未启用时只用 ffprobe 探测：编码、分辨率、码率、HDR 与 REMUX 判定都不受影响； ", -1),
                        _createElementVNode("strong", null, "但蓝光原盘的字幕与音轨语言识别不出来", -1),
                        _createTextVNode("， CNSUB（中字）与国配相关规则层会缺一半依据，判定可能退化为“需人工确认”。 需要区分中字/国配时再打开此开关。 ", -1)
                      ]))]))
                    : (_openBlock(), _createElementBlock("div", _hoisted_4, [
                        _cache[20] || (_cache[20] = _createElementVNode("div", { class: "font-weight-medium mb-1" }, "作用（不装也能用，但字幕与音轨语言会缺）", -1)),
                        _cache[21] || (_cache[21] = _createElementVNode("div", null, [
                          _createTextVNode("· "),
                          _createElementVNode("strong", null, "蓝光 m2ts 的轨道语言"),
                          _createTextVNode("：ffprobe 不解析蓝光 PMT 语言描述符（实测语言字段全为空）， 只有 mkvmerge 能读出 "),
                          _createElementVNode("code", null, "sub chi"),
                          _createTextVNode("、"),
                          _createElementVNode("code", null, "dts hd ma chi"),
                          _createTextVNode(" 这类信息。")
                        ], -1)),
                        _cache[22] || (_cache[22] = _createElementVNode("div", null, "· 拿不到语言时，规则组里的 CNSUB（中字）、SPECSUB（特效字幕）与国配层都无法判定， 带有中字的版本可能被当作“无中字”处理。", -1)),
                        _createElementVNode("div", _hoisted_5, " 当前版本：" + _toDisplayString(mkvtoolnix.value.version || '未安装'), 1),
                        (mkvtoolnix.value.hint)
                          ? (_openBlock(), _createElementBlock("div", _hoisted_6, _toDisplayString(mkvtoolnix.value.hint), 1))
                          : _createCommentVNode("", true)
                      ])),
                  (form.value.enable_mkvtoolnix)
                    ? (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                        _createVNode(_component_VTextField, {
                          modelValue: form.value.mkvtoolnix_dir,
                          "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((form.value.mkvtoolnix_dir) = $event)),
                          label: "MKVToolNix 安装目录",
                          density: "compact",
                          "hide-details": "",
                          placeholder: "/config/tools/mkvtoolnix",
                          class: "mt-3",
                          onBlur: refreshMkvToolnix
                        }, null, 8, ["modelValue"]),
                        _cache[30] || (_cache[30] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, [
                          _createTextVNode(" 默认 "),
                          _createElementVNode("code", null, "/config/tools/mkvtoolnix"),
                          _createTextVNode("（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别； 在线安装与离线解包都会装到这里。改成其他路径需先保存设置才会生效。 ")
                        ], -1)),
                        _createElementVNode("div", _hoisted_7, [
                          (mkvtoolnix.value.x86_64)
                            ? (_openBlock(), _createBlock(_component_VBtn, {
                                key: 0,
                                size: "small",
                                color: "primary",
                                variant: "flat",
                                "prepend-icon": "mdi-download",
                                loading: mkvtoolnixLoading.value,
                                onClick: _cache[13] || (_cache[13] = $event => (doInstallMkvToolnix('online')))
                              }, {
                                default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
                                  _createTextVNode("在线安装", -1)
                                ]))]),
                                _: 1
                              }, 8, ["loading"]))
                            : _createCommentVNode("", true),
                          _createVNode(_component_VBtn, {
                            size: "small",
                            variant: "tonal",
                            "prepend-icon": "mdi-package-variant",
                            loading: mkvtoolnixLoading.value,
                            onClick: _cache[14] || (_cache[14] = $event => (doInstallMkvToolnix('offline')))
                          }, {
                            default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                              _createTextVNode("从安装目录解包安装", -1)
                            ]))]),
                            _: 1
                          }, 8, ["loading"]),
                          _createVNode(_component_VBtn, {
                            size: "small",
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            onClick: refreshMkvToolnix
                          }, {
                            default: _withCtx(() => [...(_cache[25] || (_cache[25] = [
                              _createTextVNode("刷新状态", -1)
                            ]))]),
                            _: 1
                          })
                        ]),
                        (mkvtoolnixMessage.value)
                          ? (_openBlock(), _createBlock(_component_VAlert, {
                              key: 0,
                              type: "info",
                              variant: "tonal",
                              density: "compact",
                              class: "mt-2"
                            }, {
                              default: _withCtx(() => [
                                _createTextVNode(_toDisplayString(mkvtoolnixMessage.value), 1)
                              ]),
                              _: 1
                            }))
                          : _createCommentVNode("", true),
                        _createVNode(_component_VExpansionPanels, {
                          variant: "accordion",
                          flat: "",
                          class: "mt-2"
                        }, {
                          default: _withCtx(() => [
                            (mkvtoolnix.value.x86_64)
                              ? (_openBlock(), _createBlock(_component_VExpansionPanel, { key: 0 }, {
                                  default: _withCtx(() => [
                                    _createVNode(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                      default: _withCtx(() => [...(_cache[26] || (_cache[26] = [
                                        _createTextVNode("在线安装（仅 x86_64）", -1)
                                      ]))]),
                                      _: 1
                                    }),
                                    _createVNode(_component_VExpansionPanelText, { class: "text-caption" }, {
                                      default: _withCtx(() => [...(_cache[27] || (_cache[27] = [
                                        _createElementVNode("div", null, "1. 点上面的「在线安装」，插件会通过 MoviePilot 设置里的代理下载官方 AppImage。", -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("2. 下载地址："),
                                          _createElementVNode("code", null, "https://mkvtoolnix.download/appimage/MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                          _createTextVNode("（默认尝试 104.0、103.0）。")
                                        ], -1),
                                        _createElementVNode("div", null, [
                                          _createTextVNode("3. 下载后自动解包到 "),
                                          _createElementVNode("code", null, "/config/tools/mkvtoolnix"),
                                          _createTextVNode("，该目录在持久化卷上，容器重建不会丢失。")
                                        ], -1),
                                        _createElementVNode("div", { class: "text-medium-emphasis mt-1" }, "直连官方源通常只有十几 KB/s，务必确认 MoviePilot 已配置代理，否则会非常慢。", -1)
                                      ]))]),
                                      _: 1
                                    })
                                  ]),
                                  _: 1
                                }))
                              : _createCommentVNode("", true),
                            _createVNode(_component_VExpansionPanel, null, {
                              default: _withCtx(() => [
                                _createVNode(_component_VExpansionPanelTitle, { class: "text-caption" }, {
                                  default: _withCtx(() => [...(_cache[28] || (_cache[28] = [
                                    _createTextVNode("离线安装（x86_64 / ARM 通用）", -1)
                                  ]))]),
                                  _: 1
                                }),
                                _createVNode(_component_VExpansionPanelText, { class: "text-caption" }, {
                                  default: _withCtx(() => [...(_cache[29] || (_cache[29] = [
                                    _createElementVNode("div", { class: "font-weight-medium mb-1" }, "x86_64", -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("在能上网的电脑打开 "),
                                      _createElementVNode("a", {
                                        href: "https://mkvtoolnix.download/downloads.html",
                                        target: "_blank",
                                        rel: "noopener"
                                      }, "mkvtoolnix.download/downloads.html"),
                                      _createTextVNode("，")
                                    ], -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("下载 “Linux AppImage” 的 "),
                                      _createElementVNode("code", null, "MKVToolNix_GUI-<版本>-x86_64.AppImage"),
                                      _createTextVNode("，")
                                    ], -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("把它放进 "),
                                      _createElementVNode("code", null, "/config/tools/mkvtoolnix/"),
                                      _createTextVNode("，再点上面的「从安装目录解包安装」。")
                                    ], -1),
                                    _createElementVNode("div", { class: "font-weight-medium mt-2 mb-1" }, "ARM（aarch64 / armv7）", -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("官方"),
                                      _createElementVNode("strong", null, "不提供"),
                                      _createTextVNode(" ARM 的 AppImage，需要下载发行版软件包：")
                                    ], -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("· Debian / Ubuntu："),
                                      _createElementVNode("code", null, "pkgs.org"),
                                      _createTextVNode(" 搜 mkvtoolnix，下载 "),
                                      _createElementVNode("code", null, "mkvtoolnix_*_arm64.deb"),
                                      _createTextVNode("（或 armhf）")
                                    ], -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("· Alpine："),
                                      _createElementVNode("code", null, "dl-cdn.alpinelinux.org"),
                                      _createTextVNode(" 对应版本目录下取 "),
                                      _createElementVNode("code", null, "mkvtoolnix-*.apk")
                                    ], -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("· Arch Linux ARM："),
                                      _createElementVNode("code", null, "archlinuxarm.org"),
                                      _createTextVNode(" 的 "),
                                      _createElementVNode("code", null, "mkvtoolnix-*.pkg.tar.*")
                                    ], -1),
                                    _createElementVNode("div", null, [
                                      _createTextVNode("解包 deb："),
                                      _createElementVNode("code", null, "ar x 包.deb && tar -xf data.tar.*"),
                                      _createTextVNode("，把 "),
                                      _createElementVNode("code", null, "usr/bin/mkvmerge"),
                                      _createTextVNode("、"),
                                      _createElementVNode("code", null, "mkvextract"),
                                      _createTextVNode(" 和 "),
                                      _createElementVNode("code", null, "usr/lib/*"),
                                      _createTextVNode(" 里的 "),
                                      _createElementVNode("code", null, "lib*.so*"),
                                      _createTextVNode(" 复制到 "),
                                      _createElementVNode("code", null, "/config/tools/mkvtoolnix/"),
                                      _createTextVNode("（库放 "),
                                      _createElementVNode("code", null, "lib/"),
                                      _createTextVNode(" 子目录）。")
                                    ], -1),
                                    _createElementVNode("div", { class: "mt-2 text-medium-emphasis" }, [
                                      _createTextVNode(" 也可以直接在容器里用发行版包管理器安装（如 "),
                                      _createElementVNode("code", null, "apk add mkvtoolnix"),
                                      _createTextVNode("），插件会自动回退到系统 PATH 里的 mkvmerge；但容器重建后需要重装。 ")
                                    ], -1)
                                  ]))]),
                                  _: 1
                                })
                              ]),
                              _: 1
                            })
                          ]),
                          _: 1
                        })
                      ], 64))
                    : _createCommentVNode("", true)
                ]),
                _: 1
              })
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VRow, { class: "mt-1" }, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, { cols: "12" }, {
            default: _withCtx(() => [
              _createVNode(_component_VSwitch, {
                modelValue: form.value.clean_orphan_nfo,
                "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((form.value.clean_orphan_nfo) = $event)),
                label: "扫描时删除没有对应视频的冗余 NFO",
                density: "comfortable",
                "hide-details": ""
              }, null, 8, ["modelValue"]),
              _cache[31] || (_cache[31] = _createElementVNode("div", { class: "text-caption text-medium-emphasis ml-1 mt-1" }, [
                _createTextVNode(" 同一部电影换版本后，旧版本的 NFO 常留在目录里，例如目录中已有 "),
                _createElementVNode("code", null, "下水道 (1957).mkv"),
                _createTextVNode("，旁边还躺着 "),
                _createElementVNode("code", null, "下水道 (1957) 1080p PCM.nfo"),
                _createTextVNode("。 这类文件已经不对应任何视频，却会让按文件名识别版本的插件误以为存在第二个版本， 从而出现“重复”误报。"),
                _createElementVNode("br"),
                _createTextVNode(" 开启后，每次扫描会检查每个电影目录：以正片文件名为基准，把“去掉 1080p/2160p、H.265、 DTSHD-MA、TrueHD、Atmos 等规格后缀后与正片同名”的多余 NFO 视为残留并删除。"),
                _createElementVNode("br"),
                _createTextVNode(" 保护规则：与正片同名的 NFO 始终保留；目录里没有任何正片、或只有原盘结构时不做处理； 无关的 NFO（片名不同）不会被删除；字幕与图片一律不动。"),
                _createElementVNode("br"),
                _createTextVNode(" 默认关闭。开启后删除不可撤销，建议先手动核对几个目录再决定是否常开。 ")
              ], -1))
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      (loadError.value)
        ? (_openBlock(), _createBlock(_component_VAlert, {
            key: 0,
            type: "error",
            variant: "tonal",
            class: "mt-3",
            density: "compact"
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(loadError.value), 1)
            ]),
            _: 1
          }))
        : _createCommentVNode("", true),
      _createVNode(_component_VAlert, {
        type: "info",
        variant: "tonal",
        class: "mt-3",
        density: "compact"
      }, {
        default: _withCtx(() => [...(_cache[32] || (_cache[32] = [
          _createTextVNode(" 每个映射组把「设定-规则-优先级规则组」里的一个规则组与「设定-目录」里的一个媒体库目录绑定； 同一部电影的原盘（BDMV 原盘目录或 ISO 镜像）与单文件按该规则组层级比对。 规则组或目录变化后重新打开本页即可看到最新选项。 ", -1)
        ]))]),
        _: 1
      }),
      _createVNode(_component_VAlert, {
        type: "info",
        variant: "tonal",
        class: "mt-2",
        density: "compact"
      }, {
        default: _withCtx(() => [...(_cache[33] || (_cache[33] = [
          _createTextVNode(" 实时监控：MoviePilot 整理完成后立即检查该电影目录是否同时存在原盘（含 ISO 镜像）与单文件， 并每分钟扫描映射组目录中刚有写入变化的电影目录兜底。只检查单个目录，不会触发全库扫描； 监控到重复后通知沿用「扫描完成」与「自动/手动整理完成」模板。 ", -1)
        ]))]),
        _: 1
      }),
      _createVNode(_component_VCard, {
        variant: "tonal",
        class: "mt-3"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_VCardTitle, { class: "text-subtitle-1 d-flex align-center" }, {
            default: _withCtx(() => [
              _cache[34] || (_cache[34] = _createTextVNode(" 规则组 ↔ 媒体库目录 映射 ", -1)),
              _createVNode(_component_VSpacer),
              _createElementVNode("span", _hoisted_8, "共 " + _toDisplayString(mappingCount.value) + " 组", 1)
            ]),
            _: 1
          }),
          _createVNode(_component_VCardText, null, {
            default: _withCtx(() => [
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(form.value.mappings, (row, index) => {
                return (_openBlock(), _createBlock(_component_VRow, {
                  key: index,
                  align: "center"
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_VCol, {
                      cols: "12",
                      md: "2"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_VSwitch, {
                          modelValue: row.enabled,
                          "onUpdate:modelValue": $event => ((row.enabled) = $event),
                          label: "启用",
                          "hide-details": "",
                          density: "compact"
                        }, null, 8, ["modelValue", "onUpdate:modelValue"])
                      ]),
                      _: 2
                    }, 1024),
                    _createVNode(_component_VCol, {
                      cols: "12",
                      md: "5"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_VSelect, {
                          modelValue: row.rule_group,
                          "onUpdate:modelValue": $event => ((row.rule_group) = $event),
                          label: "优先级规则组",
                          items: ruleGroups.value,
                          clearable: "",
                          density: "compact",
                          "hide-details": ""
                        }, null, 8, ["modelValue", "onUpdate:modelValue", "items"])
                      ]),
                      _: 2
                    }, 1024),
                    _createVNode(_component_VCol, {
                      cols: "12",
                      md: "4"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_VSelect, {
                          modelValue: row.media_directory,
                          "onUpdate:modelValue": $event => ((row.media_directory) = $event),
                          label: "媒体库目录",
                          items: libraries.value,
                          clearable: "",
                          density: "compact",
                          "hide-details": ""
                        }, null, 8, ["modelValue", "onUpdate:modelValue", "items"])
                      ]),
                      _: 2
                    }, 1024),
                    _createVNode(_component_VCol, {
                      cols: "12",
                      md: "1"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_VBtn, {
                          icon: "mdi-delete",
                          variant: "text",
                          color: "error",
                          size: "small",
                          onClick: $event => (removeMapping(index))
                        }, null, 8, ["onClick"])
                      ]),
                      _: 2
                    }, 1024)
                  ]),
                  _: 2
                }, 1024))
              }), 128)),
              (!mappingCount.value)
                ? (_openBlock(), _createBlock(_component_VAlert, {
                    key: 0,
                    type: "warning",
                    variant: "tonal",
                    density: "compact",
                    class: "mt-2"
                  }, {
                    default: _withCtx(() => [...(_cache[35] || (_cache[35] = [
                      _createTextVNode(" 尚未配置映射组：点击“生成映射组”按现有电影类媒体库目录生成。 ", -1)
                    ]))]),
                    _: 1
                  }))
                : _createCommentVNode("", true)
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_VRow, { class: "mt-2" }, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VBtn, {
                block: "",
                color: "primary",
                variant: "tonal",
                "prepend-icon": "mdi-plus",
                onClick: addMapping
              }, {
                default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
                  _createTextVNode("添加映射组", -1)
                ]))]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VBtn, {
                block: "",
                color: "secondary",
                variant: "tonal",
                "prepend-icon": "mdi-auto-fix",
                onClick: generateMappings
              }, {
                default: _withCtx(() => [...(_cache[37] || (_cache[37] = [
                  _createTextVNode(" 生成映射组 ", -1)
                ]))]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VBtn, {
                block: "",
                color: "secondary",
                variant: "outlined",
                "prepend-icon": "mdi-link-variant",
                onClick: applyMappings
              }, {
                default: _withCtx(() => [...(_cache[38] || (_cache[38] = [
                  _createTextVNode(" 应用映射组 ", -1)
                ]))]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_VCol, {
            cols: "12",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_VBtn, {
                block: "",
                color: "success",
                variant: "flat",
                "prepend-icon": "mdi-content-save",
                onClick: saveAllSettings
              }, {
                default: _withCtx(() => [...(_cache[39] || (_cache[39] = [
                  _createTextVNode(" 保存设置 ", -1)
                ]))]),
                _: 1
              })
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _cache[40] || (_cache[40] = _createElementVNode("div", { class: "text-caption text-medium-emphasis mt-1" }, " “应用映射组”只提交映射组表格；其余开关、清理模式、周期与排除路径请用“保存设置”一并保存。 ", -1)),
      _createVNode(_component_VRow, { class: "mt-2" }, {
        default: _withCtx(() => [
          _createVNode(_component_VCol, { cols: "12" }, {
            default: _withCtx(() => [
              _createVNode(_component_VTextarea, {
                modelValue: form.value.exclude_paths,
                "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((form.value.exclude_paths) = $event)),
                label: "排除路径",
                rows: "2",
                placeholder: "每行一个目录",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      })
    ]),
    _: 1
  }))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-904961fd"]]);

export { Config as default };
