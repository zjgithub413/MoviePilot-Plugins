import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import AppPage from './__federation_expose_AppPage-B8HUvz_N.js';

const {openBlock:_openBlock,createBlock:_createBlock} = await importShared('vue');


const _sfc_main = {
  __name: 'Page',
  props: {
  api: {
    type: Object,
    default: () => ({}),
  },
  pluginId: {
    type: String,
    default: 'MovieDuplicateLimiter',
  },
  navKey: {
    type: String,
    default: 'main',
  },
},
  setup(__props) {



return (_ctx, _cache) => {
  return (_openBlock(), _createBlock(AppPage, {
    api: __props.api,
    "plugin-id": __props.pluginId,
    "nav-key": __props.navKey
  }, null, 8, ["api", "plugin-id", "nav-key"]))
}
}

};

export { _sfc_main as default };
