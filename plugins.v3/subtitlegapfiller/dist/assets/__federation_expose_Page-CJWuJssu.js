import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import AppPage from './__federation_expose_AppPage-phN8dbpc.js';
import { _ as _export_sfc } from './SettingsPane-ToINMzi4.js';

const {createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "sgf-detail" };


const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'SubtitleGapFiller' },
},
  emits: ['action', 'switch', 'close'],
  setup(__props, { emit: __emit }) {

/**
 * 插件详情页组件：复用侧栏工作台的总览分区。
 */

const emit = __emit;

return (_ctx, _cache) => {
  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(AppPage, {
      api: __props.api,
      "plugin-id": __props.pluginId,
      "nav-key": "overview",
      onRefresh: _cache[0] || (_cache[0] = $event => (emit('action', { type: 'refresh' })))
    }, null, 8, ["api", "plugin-id"])
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-4d565005"]]);

export { Page as default };
