<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { loadOptions, setApi, loadMkvToolnix, installMkvToolnix, uninstallMkvToolnix, loadMountCapability, loadConfig, saveConfig } from '../../api.js'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'BDmvRemuxer' },
  // 弹窗场景（「我的插件-设置」）由外层顶部栏提供保存/关闭按钮，这里隐藏自带的动作按钮
  hideActions: { type: Boolean, default: false },
})

const emit = defineEmits(['notify', 'notify-error'])

const tab = ref('basic')
const loading = ref(true)
const saving = ref(false)

const libraries = ref([])
const downloadDirs = ref([])
const loadError = ref('')
const cronOpen = ref(false)

// 挂载能力检测（ISO 扫描需要 CAP_SYS_ADMIN 与 /dev/loop*）
const mountCapability = ref(null)
const capabilityLoading = ref(false)

async function refreshCapability() {
  capabilityLoading.value = true
  try {
    const data = await loadMountCapability()
    if (data && data.success !== false) mountCapability.value = data
    else mountCapability.value = null
  } catch (err) {
    mountCapability.value = null
  } finally {
    capabilityLoading.value = false
  }
}

// MKVToolNix 状态与安装
const mkvtoolnix = ref({ available: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '' })
const mkvtoolnixLoading = ref(false)
const mkvtoolnixMessage = ref('')

async function refreshMkvToolnix() {
  try {
    const data = await loadMkvToolnix()
    if (data && data.success !== false) mkvtoolnix.value = data
  } catch (err) {
    // 状态读取失败不影响其它设置项
  }
}

async function doInstallMkvToolnix(mode) {
  mkvtoolnixLoading.value = true
  mkvtoolnixMessage.value = mode === 'offline' ? '正在解包离线包…' : '正在下载安装（走 MoviePilot 代理），请稍候…'
  try {
    const data = await installMkvToolnix(mode)
    if (data && data.status) mkvtoolnix.value = data.status
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '完成'
    if (data && data.success) await refreshMkvToolnix()
  } catch (err) {
    mkvtoolnixMessage.value = '安装失败：' + (err && err.message ? err.message : err)
  } finally {
    mkvtoolnixLoading.value = false
  }
}

// 卸载 MKVToolNix：只删安装目录里装的可执行文件与 lib/，不动离线安装包
async function doUninstallMkvToolnix() {
  mkvtoolnixLoading.value = true
  mkvtoolnixMessage.value = '正在卸载 MKVToolNix…'
  try {
    const data = await uninstallMkvToolnix()
    if (data && data.status) mkvtoolnix.value = data.status
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '已卸载'
    await refreshMkvToolnix()
  } catch (err) {
    mkvtoolnixMessage.value = '卸载失败：' + (err && err.message ? err.message : err)
  } finally {
    mkvtoolnixLoading.value = false
  }
}

// 表单默认值
const defaults = {
  enabled: false,
  onlyonce: false,
  notify: true,
  process_mode: 'auto',
  show_sidebar_nav: true,
  clean_library: true,
  clean_download: false,
  scan_iso: false,
  clean_library_iso: true,
  clean_iso: true,
  lock_subscribe_priority: false,
  cron: '0 3 * * *',
  libraries: [],
  download_paths: [],
  ffmpeg_path: 'ffmpeg',
  timeout_hours: 6,
  track_index: 0,
  audio_mode: 'all',
  keep_disc_subtitles: true,
  enable_mkvtoolnix: false,
  mkvtoolnix_dir: '/config/tools/mkvtoolnix',
}

// 深拷贝配置，避免直接修改宿主传入对象
function cloneConfig(source) {
  if (!source || typeof source !== 'object') return {}
  return JSON.parse(JSON.stringify(source))
}

const form = ref(cloneConfig(defaults))

// 打开 ISO 扫描时自动检测挂载能力；关闭时清空提示（必须定义在 form 之后）
watch(() => form.value.scan_iso, (enabled) => {
  if (enabled) refreshCapability()
  else mountCapability.value = null
})

const cronLocale = {
  '*': { day: { value: { text: '{{value.alt}}号' }, range: { text: '{{start.alt}}号-{{end.alt}}号' } },
        dayOfWeek: { empty: { text: '一周的每一天' } }, hour: { empty: { text: '每小时' } },
        minute: { empty: { text: '每分钟' } } },
  week: { text: '周' },
  'q-minute': { text: '分钟' },
  'q-hour': { text: '小时' },
}

const priorityModeItems = [
  { title: '不进行任何操作（保持订阅原有优先级）', value: 'off' },
  { title: '赋分 +1 档（仍可继续参与洗版）', value: 'bump' },
  { title: '直接赋分 100（停止洗版，视为最佳版本）', value: 'lock' },
]

const modeItems = [
  { title: '手动整理（进入待整理的影视由我在待整理页面确认整理）', value: 'manual' },
  { title: '自动整理（进入待整理的影视自动开始整理，失败继续下一部）', value: 'auto' },
]

// 自动整理的音轨保留策略
const audioModeOptions = [
  { title: '全部音轨（推荐）', value: 'all' },
  { title: '只留第一条音轨', value: 'first' },
  { title: '保留主音轨（优先无损）', value: 'main' },
]

// 字幕轨保留策略：0 表示全部保留；其余为第几条字幕轨，顺序与常见原盘一致
const subtitleTrackOptions = [
  { title: '全部字幕（推荐）', value: 0 },
  { title: '第 1 条（常见正片中文字幕）', value: 1 },
  { title: '第 2 条', value: 2 },
  { title: '第 3 条', value: 3 },
  { title: '第 4 条', value: 4 },
]

const libraryValues = computed(() => (form.value.libraries || []).map(item => item.name))
const downloadValues = computed(() => (form.value.download_paths || []).map(item => item.name))

// 读取宿主「设定-目录」中的媒体库目录与下载目录
async function fetchOptions() {
  try {
    const data = await loadOptions()
    libraries.value = (data && data.libraries) || []
    downloadDirs.value = (data && data.download_dirs) || []
    if (!libraries.value.length && !downloadDirs.value.length) {
      loadError.value = '未读取到本地媒体库目录，请先在“设定-目录”中添加并保存本地目录'
    }
  } catch (err) {
    loadError.value = '读取目录失败：' + (err && err.message ? err.message : err)
  }
}


// 把选中的目录名转换为 {name, path}，路径以宿主当前配置为准
function toRows(names, options) {
  return (names || []).map(name => {
    const hit = (options || []).find(item => item.value === name)
    return { name, path: hit ? hit.path : '' }
  })
}

// 由下拉选择生成扫描目录
function onLibraryChange(values) {
  form.value.libraries = toRows(values, libraries.value)
}

// 由下拉选择生成下载目录
function onDownloadChange(values) {
  form.value.download_paths = toRows(values, downloadDirs.value)
}

// 接收可视化 cron 选择结果，统一保存为“分 时 日 月 周”
function onCronChange(value) {
  const next = String(value || '').trim()
  if (next) form.value.cron = next
}

/**
 * 读取已保存配置并重建表单。
 */
async function loadConfigFromServer() {
  loading.value = true
  try {
    const data = await loadConfig()
    const model = (data && (data.model || data)) || {}
    resetForm(model)
  } catch (err) {
    emit('notify-error', '读取配置失败：' + (err && err.message ? err.message : err))
  } finally {
    loading.value = false
  }
}

/**
 * 保存整份设置。
 */
async function saveAll() {
  if (saving.value) return
  saving.value = true
  try {
    const data = await saveConfig(cloneConfig(form.value))
    if (data && data.success === false) {
      emit('notify-error', (data && data.message) || '保存设置失败')
      return
    }
    if (data && data.model) resetForm(data.model)
    emit('notify', (data && data.message) || '设置已保存')
  } catch (err) {
    emit('notify-error', '保存设置失败：' + (err && err.message ? err.message : err))
  } finally {
    saving.value = false
  }
}

/**
 * 用宿主已保存配置重建表单。
 * @param {object} source 配置
 */
function resetForm(source) {
  form.value = Object.assign(cloneConfig(defaults), cloneConfig(source))
  if (!Array.isArray(form.value.libraries)) form.value.libraries = []
  if (!Array.isArray(form.value.download_paths)) form.value.download_paths = []
}

onMounted(() => {
  try {
    if (props.api && typeof props.api.get === 'function') setApi(props.api)
  } catch (err) {
    // 宿主未注入客户端时忽略
  }
  refreshMkvToolnix()
  loadConfigFromServer()
  fetchOptions()
})

// 「我的插件-设置」弹窗的顶部栏通过 ref 调用保存，与页头保存按钮走同一段逻辑
defineExpose({ save: saveAll, saving })

</script>

<template>
  <section class="pane">
    <div class="pane-head">
      <div>
        <h2>设置</h2>
        <p>基本开关、媒体目录与媒体扫描；所有字段与「我的插件-设置」共用同一份配置</p>
      </div>
      <div v-if="!hideActions" class="pane-actions">
        <v-btn color="success" variant="flat" prepend-icon="mdi-content-save" :loading="saving" @click="saveAll">保存</v-btn>
      </div>
    </div>

    <v-alert v-if="loadError" type="warning" variant="tonal" density="compact">{{ loadError }}</v-alert>

    <v-tabs v-model="tab" density="compact" show-arrows>
      <v-tab value="basic">基本</v-tab>
      <v-tab value="library">媒体目录</v-tab>
      <v-tab value="scan">媒体扫描</v-tab>
    </v-tabs>
    <v-divider />

    <div v-if="loading" class="loading">加载中…</div>

    <VWindow v-else v-model="tab" :touch="false">
      <!-- ============ 基本 ============ -->
      <VWindowItem value="basic">
        <VCard variant="tonal" class="block">
          <VCardTitle class="text-subtitle-1">基本开关</VCardTitle>
          <VCardText>
            <VRow dense>
              <VCol cols="12" md="3"><VSwitch v-model="form.enabled" label="启用插件" hide-details /></VCol>
              <VCol cols="12" md="3"><VSwitch v-model="form.onlyonce" label="立即运行一次" hide-details /></VCol>
              <VCol cols="12" md="3"><VSwitch v-model="form.notify" label="发送通知" hide-details /></VCol>
              <VCol cols="12" md="3">
                <div class="cron-wrap">
                  <VTextField
                    :model-value="form.cron"
                    label="检查周期"
                    readonly
                    density="comfortable"
                    hide-details
                    append-inner-icon="mdi-clock-outline"
                    @click:control="cronOpen = !cronOpen"
                    @click:append-inner="cronOpen = !cronOpen"
                  />
                  <VExpandTransition>
                    <VCard v-if="cronOpen" variant="tonal" class="mt-2 cron-panel">
                      <VCardText class="pa-2">
                        <VCronVuetify
                          :model-value="form.cron"
                          :custom-locale="cronLocale"
                          locale="zh-cn"
                          @update:model-value="onCronChange"
                        />
                      </VCardText>
                    </VCard>
                  </VExpandTransition>
                </div>
              </VCol>
            </VRow>
            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSelect v-model="form.process_mode" label="整理模式" :items="modeItems" hide-details />
              </VCol>
              <VCol cols="12" md="6">
                <VSwitch v-model="form.show_sidebar_nav" label="在侧边栏“整理”下显示插件入口" hide-details />
              </VCol>
            </VRow>
            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSwitch v-model="form.use_tmdb_poster" label="本地找不到海报时从 TMDB 取海报" hide-details />
                <div class="text-caption text-medium-emphasis mt-1">
                  复用 MoviePilot 已配置的 TMDB：媒体目录里没有 poster.jpg / folder.jpg / cover.jpg 等本地海报时，
                  按片名与年份查询 TMDB，把海报下载到插件缓存目录后显示在海报墙上
                </div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>

        <VCard variant="tonal" class="mt-3">
          <VCardTitle class="text-subtitle-1">转封装参数</VCardTitle>
          <VCardSubtitle class="text-caption">
            以下参数在自动整理时生效；预览里手动选定的音轨、字幕优先于这里的设置。
          </VCardSubtitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VTextField v-model="form.ffmpeg_path" label="ffmpeg 路径" density="compact" hide-details />
                <div class="text-caption text-medium-emphasis mt-1">
                  调用 ffmpeg 的程序名或完整路径。容器自带 ffmpeg，保持默认 ffmpeg 即可；
                  换成自定义镜像后找不到命令时，可填写绝对路径。
                </div>
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="form.timeout_hours"
                  label="单部超时（小时）"
                  type="number"
                  min="1"
                  max="48"
                  density="compact"
                  hide-details
                />
                <div class="text-caption text-medium-emphasis mt-1">
                  单部电影的超时上限，范围 1 到 48 小时。超时即终止该部并记为失败，不会留下半成品文件。
                  转封装是流复制、不重新编码，一般几十分钟内完成；超大原盘或慢速网络存储才需要调大。
                </div>
              </VCol>
            </VRow>
            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSelect
                  v-model="form.audio_mode"
                  label="自动整理音轨保留"
                  :items="audioModeOptions"
                  density="compact"
                  hide-details
                />
                <div class="text-caption text-medium-emphasis mt-1">
                  自动整理时保留哪些音轨。全部音轨最稳妥；只留第一条体积最小；
                  保留主音轨会优先选无损格式（TrueHD、DTS-HD MA、LPCM）中声道最多的一条。
                  也可以在预览中逐条点选需要的音轨，预览的选择优先于这里。
                </div>
              </VCol>
              <VCol cols="12" md="6">
                <VSwitch v-model="form.keep_disc_subtitles" label="保留原盘字幕" hide-details />
                <div class="text-caption text-medium-emphasis mt-1">
                  关闭后输出的 MKV 不含原盘字幕，适合统一使用外挂字幕。
                  原盘字幕多为图形字幕（PGS），无法转成文本字幕，只能原样搬进 MKV。
                </div>
              </VCol>
            </VRow>
            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSelect
                  v-model.number="form.track_index"
                  label="自动整理字幕轨保留"
                  :items="subtitleTrackOptions"
                  :disabled="!form.keep_disc_subtitles"
                  density="compact"
                  hide-details
                />
                <div class="text-caption text-medium-emphasis mt-1">
                  自动整理时保留哪条字幕轨。不确定哪条是中文时选全部字幕，播放器里再切换；
                  也可以在预览中逐条点选需要的字幕，预览的选择优先于这里。
                </div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>

        <VCard variant="tonal" class="mt-3">
          <VCardTitle class="text-subtitle-1">转封装完成后的订阅优先级处理</VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VSelect
                  v-model="form.subscribe_priority_mode"
                  label="转封装完成后的订阅优先级处理"
                  :items="priorityModeItems"
                  density="compact"
                  hide-details
                />
                <div class="text-caption text-medium-emphasis mt-1">
                  只作用于已存在且开启洗版的电影订阅；没有订阅或未开启洗版的不会处理。
                </div>
              </VCol>
              <VCol cols="12" md="6">
                <div class="text-caption text-medium-emphasis">
                  <div><strong>赋分 +1 档</strong>：按规则组向上找最近的一档 REMUX（通常 +1 分），能被更高档位继续洗版，不会被低优先组洗掉。</div>
                  <div class="mt-1"><strong>直接赋分 100</strong>：标记为已完成，MoviePilot 不再为它洗版；以后即使出现更高版本也不会自动替换。</div>
                  <div class="mt-1">原盘无有效分数时，按成品分辨率取该分辨率下最低的 REMUX 档；该分辨率没有 REMUX 档（如 720P/480P）则跳过。</div>
                </div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>

        <VCard variant="tonal" class="mt-3">
          <VCardTitle class="text-subtitle-1 d-flex flex-wrap align-center" style="gap: 4px 8px;">
            <span class="me-auto">MKVToolNix</span>
            <VChip
              v-if="form.enable_mkvtoolnix"
              size="small"
              :color="mkvtoolnix.installed ? 'success' : 'warning'"
              variant="tonal"
            >
              {{ mkvtoolnix.installed ? '已就绪' : '未安装' }}
            </VChip>
            <VChip v-else size="small" variant="tonal">使用 ffmpeg</VChip>
          </VCardTitle>
          <VCardText class="pb-0 pt-0">
            <VSwitch
              v-model="form.enable_mkvtoolnix"
              label="启用 MKVToolNix（可选）"
              density="compact"
              hide-details
              inset
              class="mkv-switch"
            />
          </VCardText>
          <VCardText v-if="!form.enable_mkvtoolnix" class="text-caption text-medium-emphasis">
            未启用时全程只用 ffmpeg 转封装：普通蓝光与 HDR10 不受影响；
            <strong>双层杜比视界会退化为 HDR10</strong>，DVD 分卷的字幕也可能丢失。
            需要这两项能力时再打开此开关。
          </VCardText>
          <VCardText v-else>
            <div class="text-caption mb-2">
              <div class="font-weight-medium mb-1">作用（不装也能用，但两项能力会受影响）</div>
              <div>· <strong>双层杜比视界（Profile 7）</strong>：ffmpeg 流复制会丢弃增强层，只有 mkvmerge 能合并 RPU。缺失时成品会退化成 HDR10。</div>
              <div>· <strong>DVD 分卷拼接的字幕保留</strong>：需要 mkvextract 导出占位字幕轨。缺失时 DVD 字幕可能丢失。</div>
              <div class="mt-1 text-medium-emphasis">
                当前：{{ mkvtoolnix.version || '未安装' }}
              </div>
              <div v-if="mkvtoolnix.mkvmerge" class="text-medium-emphasis mkv-path">
                {{ mkvtoolnix.mkvmerge }}
              </div>
            </div>

            <VTextField
              v-model="form.mkvtoolnix_dir"
              label="MKVToolNix 安装目录"
              density="compact"
              hide-details
              class="mb-1"
              placeholder="/config/tools/mkvtoolnix"
              @blur="refreshMkvToolnix"
            />
            <div class="text-caption text-medium-emphasis mb-2">
              默认 <code>/config/tools/mkvtoolnix</code>（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别。
              在线安装与离线解包都会装到这里。
            </div>

            <VAlert v-if="mkvtoolnixMessage" type="info" variant="tonal" density="compact" class="mb-2">
              {{ mkvtoolnixMessage }}
            </VAlert>

            <div class="d-flex flex-wrap align-center mb-2" style="gap: 8px;">
              <VBtn
                v-if="mkvtoolnix.x86_64"
                size="small"
                color="primary"
                variant="flat"
                prepend-icon="mdi-download"
                :loading="mkvtoolnixLoading"
                @click="doInstallMkvToolnix('online')"
              >
                在线安装
              </VBtn>
              <VBtn
                size="small"
                variant="tonal"
                prepend-icon="mdi-package-variant"
                :loading="mkvtoolnixLoading"
                @click="doInstallMkvToolnix('offline')"
              >
                从安装目录解包安装
              </VBtn>
              <VBtn size="small" variant="text" prepend-icon="mdi-refresh" @click="refreshMkvToolnix">
                刷新状态
              </VBtn>
              <VBtn size="x-small" variant="text" color="error" :disabled="mkvtoolnixLoading || !mkvtoolnix.installed"
                    @click="doUninstallMkvToolnix">
                卸载
              </VBtn>
              <span class="text-caption text-medium-emphasis">架构：{{ mkvtoolnix.arch || '未知' }}</span>
            </div>

            <VExpansionPanels variant="accordion" flat>
              <VExpansionPanel v-if="mkvtoolnix.x86_64">
                <VExpansionPanelTitle class="text-caption">在线安装（仅 x86_64）</VExpansionPanelTitle>
                <VExpansionPanelText class="text-caption">
                  <div>1. 点上面的「在线安装」，插件会通过 MoviePilot 设置里的代理下载官方 AppImage。</div>
                  <div>2. 下载地址：<code>https://mkvtoolnix.download/appimage/MKVToolNix_GUI-&lt;版本&gt;-x86_64.AppImage</code>（默认尝试 104.0、103.0）。</div>
                  <div>3. 下载后自动解包到 <code>/config/tools/mkvtoolnix</code>，该目录在持久化卷上，容器重建不会丢失。</div>
                  <div class="text-medium-emphasis mt-1">直连官方源通常只有十几 KB/s，务必确认 MoviePilot 已配置代理，否则会非常慢。</div>
                </VExpansionPanelText>
              </VExpansionPanel>

              <VExpansionPanel>
                <VExpansionPanelTitle class="text-caption">离线安装（x86_64 / ARM 通用）</VExpansionPanelTitle>
                <VExpansionPanelText class="text-caption">
                  <div class="font-weight-medium mb-1">x86_64</div>
                  <div>在能上网的电脑打开 <a href="https://mkvtoolnix.download/downloads.html" target="_blank" rel="noopener">mkvtoolnix.download/downloads.html</a>，</div>
                  <div>下载 “Linux AppImage” 的 <code>MKVToolNix_GUI-&lt;版本&gt;-x86_64.AppImage</code>，</div>
                  <div>把它放进 <code>/config/tools/mkvtoolnix/</code>，再点上面的「从安装目录解包安装」。</div>

                  <div class="font-weight-medium mt-2 mb-1">ARM（aarch64 / armv7）</div>
                  <div>官方<strong>不提供</strong> ARM 的 AppImage，需要下载发行版软件包：</div>
                  <div>· Debian / Ubuntu：<code>pkgs.org</code> 搜 mkvtoolnix，下载 <code>mkvtoolnix_*_arm64.deb</code>（或 armhf）</div>
                  <div>· Alpine：<code>dl-cdn.alpinelinux.org</code> 对应版本目录下取 <code>mkvtoolnix-*.apk</code></div>
                  <div>· Arch Linux ARM：<code>archlinuxarm.org</code> 的 <code>mkvtoolnix-*.pkg.tar.*</code></div>
                  <div>解包 deb：<code>ar x 包.deb &amp;&amp; tar -xf data.tar.*</code>，把 <code>usr/bin/mkvmerge</code>、<code>mkvextract</code> 和 <code>usr/lib/*</code> 里的 <code>lib*.so*</code> 复制到 <code>/config/tools/mkvtoolnix/</code>（库放 <code>lib/</code> 子目录）。</div>
                  <div class="mt-2 text-medium-emphasis">
                    也可以直接在容器里用发行版包管理器安装（如 <code>apk add mkvtoolnix</code>），插件会自动回退到系统 PATH 里的 mkvmerge；但容器重建后需要重装。
                  </div>
                </VExpansionPanelText>
              </VExpansionPanel>
            </VExpansionPanels>
          </VCardText>
        </VCard>
      </VWindowItem>

      <!-- ============ 媒体目录 ============ -->
      <VWindowItem value="library">
        <VAlert v-if="loadError" type="warning" variant="tonal" class="mb-3" density="compact">{{ loadError }}</VAlert>
        <VCard variant="tonal" class="block">
          <VCardTitle class="text-subtitle-1">扫描范围</VCardTitle>
          <VCardText>
            <VRow>
              <VCol cols="12" md="6">
                <VSelect
                  :model-value="libraryValues"
                  :items="libraries"
                  label="媒体库目录（可多选）"
                  multiple
                  chips
                  closable-chips
                  density="compact"
                  hide-details
                  @update:model-value="onLibraryChange"
                />
              </VCol>
              <VCol cols="12" md="6">
                <VSelect
                  :model-value="downloadValues"
                  :items="downloadDirs"
                  label="下载目录（可多选，需开启“清理下载目录BDMV文件”）"
                  multiple
                  chips
                  closable-chips
                  density="compact"
                  hide-details
                  @update:model-value="onDownloadChange"
                />
              </VCol>
            </VRow>
            <div class="text-caption text-medium-emphasis mt-2">
              目录选项来自“设定-目录”中的本地目录；只处理含 BDMV/PLAYLIST 的蓝光原盘目录。
            </div>
          </VCardText>
        </VCard>
      </VWindowItem>

      <!-- ============ 媒体扫描 ============ -->
      <VWindowItem value="scan">
        <VCard variant="tonal" class="block">
          <VCardTitle class="text-subtitle-1">扫描与清理</VCardTitle>
          <VCardText>
            <VRow dense>
              <VCol cols="12" md="6">
                <VSwitch v-model="form.clean_library" label="清理媒体库BDMV文件" hide-details class="mt-1" />
                <div class="text-caption text-medium-emphasis">转封装成功后删除媒体库原盘目录中的 BDMV/CERTIFICATE 等原盘文件</div>
              </VCol>
              <VCol cols="12" md="6">
                <VSwitch v-model="form.clean_download" label="清理下载目录BDMV文件" hide-details class="mt-1" />
                <div class="text-caption text-medium-emphasis">同时处理下载目录中的原盘；关闭时下载目录中的原盘保持不动</div>
              </VCol>
            </VRow>

            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSwitch v-model="form.scan_iso" label="扫描 ISO 蓝光镜像（.iso）" hide-details class="mt-1" />
                <div class="text-caption text-medium-emphasis">
                  扫描媒体库与下载目录中的 .iso 镜像，挂载后按 BDMV 原盘转封装；需要容器可挂载 loop 镜像（CAP_SYS_ADMIN 与可见的 /dev/loop*）
                </div>
              </VCol>
              <VCol cols="12" md="6">
                <div class="text-caption text-medium-emphasis mt-1">
                  镜像清理与 BDMV 目录清理相互独立，按设置分别执行；关闭时只卸载挂载点，镜像文件保留
                </div>
              </VCol>
            </VRow>

            <VAlert
              v-if="form.scan_iso && mountCapability && !mountCapability.ok"
              type="warning"
              variant="tonal"
              density="compact"
              class="mt-2"
            >
              <div class="font-weight-medium mb-1">当前容器无法挂载 ISO：{{ mountCapability.problems.join('、') }}</div>
              <div class="text-caption">
                插件无法自行提升权限（这是容器的安全边界），需要修改容器配置后重建容器。docker-compose 在服务下加入：
              </div>
              <pre class="cap-snippet">{{ mountCapability.compose_snippet }}</pre>
              <div class="text-caption">
                或改用 <code>privileged: true</code>。改完执行 <code>docker compose up -d</code>。
                在此之前，ISO 会被跳过，BDMV 目录不受影响。
              </div>
              <VBtn size="x-small" variant="text" class="mt-1" :loading="capabilityLoading" @click="refreshCapability">
                重新检测
              </VBtn>
            </VAlert>
            <VAlert
              v-else-if="form.scan_iso && mountCapability && mountCapability.ok"
              type="success"
              variant="tonal"
              density="compact"
              class="mt-2"
            >
              挂载能力正常，可见 loop 设备 {{ mountCapability.loop_count }} 个，ISO 镜像可以正常处理。
            </VAlert>
            <VAlert
              v-else-if="form.scan_iso && capabilityLoading"
              type="info"
              variant="tonal"
              density="compact"
              class="mt-2"
            >
              正在检测容器挂载能力…
            </VAlert>

            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSwitch
                  v-model="form.clean_library_iso"
                  label="清理媒体库ISO镜像（转封装后删除 .iso）"
                  hide-details
                  class="mt-1"
                  :disabled="!form.scan_iso"
                />
                <div class="text-caption text-medium-emphasis">转封装成功后卸载并删除媒体库中的 .iso 镜像；与“清理媒体库BDMV文件”互不影响</div>
              </VCol>
              <VCol cols="12" md="6">
                <VSwitch
                  v-model="form.clean_iso"
                  label="清理下载目录ISO镜像（转封装后删除 .iso）"
                  hide-details
                  class="mt-1"
                  :disabled="!form.scan_iso"
                />
                <div class="text-caption text-medium-emphasis">转封装成功后卸载并删除下载目录中的 .iso 镜像；与“清理下载目录BDMV文件”互不影响</div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>

        <VCard variant="tonal" class="mt-3">
          <VCardTitle class="text-subtitle-1">发现与自动整理</VCardTitle>
          <VCardText>
            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSwitch v-model="form.watch_library" label="实时监控媒体库目录（发现新原盘立即加入待整理）" hide-details class="mt-1" />
                <div class="text-caption text-medium-emphasis">
                  按下面的间隔扫描「扫描范围」勾选的目录，只要出现新的蓝光原盘（BDMV 目录）或 ISO 镜像，
                  就立即加入待整理。覆盖手动拷贝、其它工具写入等所有途径，不需要经过 MoviePilot 整理
                </div>
              </VCol>
              <VCol cols="12" md="6">
                <VTextField
                  v-model.number="form.watch_interval"
                  label="监控间隔（分钟）"
                  type="number"
                  min="1"
                  max="120"
                  density="compact"
                  hide-details
                  class="mt-1"
                  :disabled="!form.watch_library"
                />
                <div class="text-caption text-medium-emphasis">1 至 120 分钟，默认 5 分钟；启用时首次运行只建立基线，不会把已有原盘重复入队</div>
              </VCol>
            </VRow>

            <VRow class="mt-2">
              <VCol cols="12" md="6">
                <VSwitch v-model="form.auto_enqueue" label="入库即整理（新原盘入库后自动加入待整理）" hide-details class="mt-1" />
                <div class="text-caption text-medium-emphasis">
                  开启后，MoviePilot 每次整理入库完成都会检查落点：若是蓝光原盘（BDMV 目录）或 ISO 镜像，
                  立即加入待整理；自动模式下会紧接着开始转封装。普通单文件入库直接忽略
                </div>
              </VCol>
              <VCol cols="12" md="6">
                <div class="text-caption text-medium-emphasis mt-1">
                  只处理上面「扫描范围」里勾选的目录内的入库；未勾选任何目录时，按扫描默认规则只覆盖本地电影/电视剧媒体库。
                  其它库（如音乐视频库）的原盘不会被接管。清理仍按上面的原盘清理开关执行。
                </div>
              </VCol>
            </VRow>
          </VCardText>
        </VCard>
      </VWindowItem>
    </VWindow>
  </section>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; min-inline-size: 0; }
.pane-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.pane-head h2 { margin: 0; font-size: 1.15rem; font-weight: 600; }
.pane-head p { margin: 3px 0 0; font-size: 0.78rem; opacity: 0.7; }
.pane-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.loading { padding: 24px; text-align: center; opacity: 0.7; }
.cron-wrap { min-width: 220px; }
.cron-panel { overflow-x: auto; }
.mkv-switch :deep(.v-label) { white-space: normal; word-break: break-word; }
.cap-snippet { background: rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 8px 10px; margin: 6px 0; font-size: 12px; line-height: 1.5; overflow-x: auto; white-space: pre; }
.mkv-path { word-break: break-all; line-height: 1.4; }
@media (max-width: 600px) {
  .mkv-switch :deep(.v-label) { font-size: 0.875rem; }
}
</style>
