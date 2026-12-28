import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, S as SettingsPane } from './SettingsPane-DS5fZCY2.js';

const {toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createVNode:_createVNode,createElementVNode:_createElementVNode,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "bdmv-config" };
const _hoisted_2 = { class: "bdmv-config__footer" };

const {ref} = await importShared('vue');


const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
},
  emits: ['save', 'close', 'switch'],
  setup(__props, { emit: __emit }) {

/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口。
 *
 * 渲染与侧边栏页面共用的 SettingsPane（分「基本 / 媒体目录 / 媒体扫描」三页），
 * 不再维护一套独立的旧表单。SettingsPane 自带读取与保存逻辑，
 * 这里只负责接住它发出的提示并显示。
 */

const emit = __emit;

const notifyText = ref('');
const notifyError = ref('');

function onNotify(text) {
  notifyText.value = text || '';
  notifyError.value = '';
}

function onNotifyError(text) {
  notifyError.value = text || '';
  notifyText.value = '';
}

return (_ctx, _cache) => {
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VBtn = _resolveComponent("VBtn");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    (notifyError.value)
      ? (_openBlock(), _createBlock(_component_VAlert, {
          key: 0,
          type: "error",
          variant: "tonal",
          density: "compact",
          class: "mb-2"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(notifyError.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    (notifyText.value)
      ? (_openBlock(), _createBlock(_component_VAlert, {
          key: 1,
          type: "success",
          variant: "tonal",
          density: "compact",
          class: "mb-2"
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(notifyText.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    _createVNode(SettingsPane, {
      api: __props.api,
      "plugin-id": __props.pluginId,
      onNotify: onNotify,
      onNotifyError: onNotifyError
    }, null, 8, ["api", "plugin-id"]),
    _createElementVNode("div", _hoisted_2, [
      _createVNode(_component_VBtn, {
        variant: "text",
        onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
      }, {
        default: _withCtx(() => [...(_cache[1] || (_cache[1] = [
          _createTextVNode("关闭", -1)
        ]))]),
        _: 1
      })
    ])
  ]))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-20cd7e8f"]]);

export { Config as default };
