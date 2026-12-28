import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, S as SettingsPane } from './SettingsPane-ToINMzi4.js';

const {createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "sgf-config" };
const _hoisted_2 = { class: "sgf-config__header" };
const _hoisted_3 = { class: "sgf-config__actions" };
const _hoisted_4 = { class: "sgf-config__body" };


const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
},
  emits: ['save', 'close', 'switch'],
  setup(__props, { emit: __emit }) {

/**
 * 插件配置页组件：MoviePilot 插件卡片里的“设置”入口，渲染完整设置面板。
 */

const emit = __emit;

return (_ctx, _cache) => {
  const _component_VBtn = _resolveComponent("VBtn");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createElementVNode("header", _hoisted_2, [
      _cache[2] || (_cache[2] = _createElementVNode("div", { class: "sgf-config__identity" }, [
        _createElementVNode("h1", null, "字幕补齐"),
        _createElementVNode("p", null, "扫描媒体库字幕缺口并自动补齐")
      ], -1)),
      _createElementVNode("div", _hoisted_3, [
        _createVNode(_component_VBtn, {
          variant: "outlined",
          "prepend-icon": "mdi-close",
          onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
        }, {
          default: _withCtx(() => [...(_cache[1] || (_cache[1] = [
            _createTextVNode("关闭", -1)
          ]))]),
          _: 1
        })
      ])
    ]),
    _createElementVNode("div", _hoisted_4, [
      _createVNode(SettingsPane, {
        api: __props.api,
        "plugin-id": __props.pluginId
      }, null, 8, ["api", "plugin-id"])
    ])
  ]))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-76282041"]]);

export { Config as default };
