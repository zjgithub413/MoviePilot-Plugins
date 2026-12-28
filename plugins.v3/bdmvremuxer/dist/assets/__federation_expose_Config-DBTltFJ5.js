import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, S as SettingsPane } from './SettingsPane-Dw8sHn9_.js';

const {createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,toDisplayString:_toDisplayString,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "bdmv-config" };
const _hoisted_2 = { class: "bdmv-config__header" };
const _hoisted_3 = { class: "bdmv-config__actions" };
const _hoisted_4 = { class: "bdmv-config__body" };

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
 * 这里只负责顶部栏（含关闭按钮）与接住它发出的提示。
 */

const emit = __emit;

const paneRef = ref(null);
const notifyText = ref('');
const notifyError = ref('');

function onSave() {
  if (paneRef.value && typeof paneRef.value.save === 'function') paneRef.value.save();
}

function onNotify(text) {
  notifyText.value = text || '';
  notifyError.value = '';
}

function onNotifyError(text) {
  notifyError.value = text || '';
  notifyText.value = '';
}

return (_ctx, _cache) => {
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VAlert = _resolveComponent("VAlert");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createElementVNode("header", _hoisted_2, [
      _cache[3] || (_cache[3] = _createElementVNode("div", { class: "bdmv-config__identity" }, [
        _createElementVNode("h1", null, "原盘封装"),
        _createElementVNode("p", null, "蓝光原盘无损转封装为 MKV")
      ], -1)),
      _createElementVNode("div", _hoisted_3, [
        _createVNode(_component_VBtn, {
          color: "success",
          variant: "flat",
          "prepend-icon": "mdi-content-save",
          loading: paneRef.value?.saving,
          onClick: onSave
        }, {
          default: _withCtx(() => [...(_cache[1] || (_cache[1] = [
            _createTextVNode("保存设置", -1)
          ]))]),
          _: 1
        }, 8, ["loading"]),
        _createVNode(_component_VBtn, {
          variant: "outlined",
          "prepend-icon": "mdi-close",
          onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
        }, {
          default: _withCtx(() => [...(_cache[2] || (_cache[2] = [
            _createTextVNode("关闭", -1)
          ]))]),
          _: 1
        })
      ])
    ]),
    _createElementVNode("div", _hoisted_4, [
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
        ref_key: "paneRef",
        ref: paneRef,
        "hide-actions": "",
        api: __props.api,
        "plugin-id": __props.pluginId,
        onNotify: onNotify,
        onNotifyError: onNotifyError
      }, null, 8, ["api", "plugin-id"])
    ])
  ]))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-4cd7a781"]]);

export { Config as default };
