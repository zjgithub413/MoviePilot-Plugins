<script setup>
import { computed, onMounted, ref } from 'vue'
import { loadOptions as fetchOptions, loadMkvToolnix, installMkvToolnix, setApi } from '../api.js'

const props = defineProps({
  initialConfig: {
    type: Object,
    default: () => ({}),
  },
  api: {
    type: Object,
    default: null,
  },
})

// apply = 只应用映射组（不关闭设置）；save = 保存整份设置（保存后关闭）
const emit = defineEmits(['apply', 'save', 'close'])

const ruleGroups = ref([])
const libraries = ref([])
const loadError = ref('')
const cronOpen = ref(false)

// MKVToolNix 状态与安装
const mkvtoolnix = ref({ available: false, installed: false, version: '', directory: '', x86_64: false, arch: '', mkvmerge: '', hint: '', hint: '' })
const mkvtoolnixLoading = ref(false)
const mkvtoolnixMessage = ref('')

// 读取 MKVToolNix 状态（版本、路径、是否就绪）
async function refreshMkvToolnix() {
  try {
    const data = await loadMkvToolnix()
    if (data && data.success !== false) mkvtoolnix.value = { ...mkvtoolnix.value, ...data }
  } catch (err) {
    mkvtoolnixMessage.value = '读取 MKVToolNix 状态失败：' + (err && err.message ? err.message : err)
  }
}

// 安装 MKVToolNix：online 走代理下载官方 AppImage，offline 解包安装目录里的包
async function doInstallMkvToolnix(mode) {
  mkvtoolnixLoading.value = true
  mkvtoolnixMessage.value = mode === 'offline' ? '正在解包离线包…' : '正在下载安装（走 MoviePilot 代理），请稍候…'
  try {
    const data = await installMkvToolnix(mode, form.value.mkvtoolnix_dir)
    if (data && data.status) mkvtoolnix.value = { ...mkvtoolnix.value, ...data.status }
    mkvtoolnixMessage.value = (data && (data.message || data.error)) || '完成'
    if (data && data.success) await refreshMkvToolnix()
  } catch (err) {
    mkvtoolnixMessage.value = '安装失败：' + (err && err.message ? err.message : err)
  } finally {
    mkvtoolnixLoading.value = false
  }
}

// 从宿主读取优先级规则组与媒体库目录，宿主配置变化后重新打开页面即可刷新。
async function loadOptions() {
  try {
    const data = await fetchOptions()
    ruleGroups.value = (data && data.rule_groups) || []
    libraries.value = (data && data.libraries) || []
    if (!ruleGroups.value.length) {
      loadError.value = '没有读取到优先级规则组，请先在“设定-优先级规则组”中创建规则组'
    }
  } catch (err) {
    loadError.value = '读取规则组与媒体库目录失败：' + (err && err.message ? err.message : err)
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
})

// 检查周期：宿主全局注册的 VCronVuetify 需要 5 段表达式，这里做 6 段（秒）与 5 段的兼容转换。
const cronParts = computed(() => String(form.value.cron || '').trim().split(/\s+/).filter(Boolean))

const cronValue5 = computed(() => {
  const parts = cronParts.value
  if (parts.length === 6) return parts.slice(1).join(' ')
  if (parts.length === 5) return parts.join(' ')
  return '0 3 * * *'
})

const cronText = computed(() => cronValue5.value)

const cronLocale = {
  '*': { day: { value: { text: '{{value.alt}}号' }, range: { text: '{{start.alt}}号-{{end.alt}}号' } },
        dayOfWeek: { empty: { text: '一周的每一天' } }, hour: { empty: { text: '每小时' } },
        minute: { empty: { text: '每分钟' } } },
  week: { text: '周' },
  'q-minute': { text: '分钟' },
  'q-hour': { text: '小时' },
}

// 接收可视化选择器的结果，统一保存为“分 时 日 月 周”。
function onCronChange(value) {
  const next = String(value || '').trim()
  if (next) form.value.cron = next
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
    if (row && row.media_directory) known[row.media_directory] = row
  })
  const fallback = ruleGroups.value.length ? ruleGroups.value[0].value : ''
  form.value.mappings = libraries.value.map(library => {
    const hit = known[library.value]
    return {
      enabled: true,
      rule_group: hit ? hit.rule_group : fallback,
      media_directory: library.value,
    }
  })
}

// 新增一条空白映射组。
function addMapping() {
  form.value.mappings = [
    ...(form.value.mappings || []),
    { enabled: true, rule_group: ruleGroups.value.length ? ruleGroups.value[0].value : '', media_directory: '' },
  ]
}

// 删除指定映射组。
function removeMapping(index) {
  const rows = [...(form.value.mappings || [])]
  rows.splice(index, 1)
  form.value.mappings = rows
}

// 仅应用映射组：提交后保持设置面板打开。
function applyMappings() {
  emit('apply', cloneConfig(form.value))
}

// 保存整份插件设置：提交后由宿主关闭设置面板。
function saveAllSettings() {
  emit('save', cloneConfig(form.value))
}

const mappingCount = computed(() => (form.value.mappings || []).length)

onMounted(() => {
  setApi(props.api)
  form.value = Object.assign(form.value, cloneConfig(props.initialConfig))
  if (!Array.isArray(form.value.mappings)) form.value.mappings = []
  loadOptions()
  refreshMkvToolnix()
})
</script>

<template>
  <VForm class="mdl-config">
    <VRow>
      <VCol cols="12" md="3">
        <VSwitch v-model="form.enabled" label="启用插件" hide-details />
      </VCol>
      <VCol cols="12" md="3">
        <VSwitch v-model="form.onlyonce" label="立即运行一次" hide-details />
      </VCol>
      <VCol cols="12" md="3">
        <VSwitch v-model="form.notify" label="发送通知" hide-details />
      </VCol>
      <VCol cols="12" md="3">
        <VSwitch v-model="form.realtime" label="实时监控新入库电影" hide-details />
      </VCol>
      <VCol cols="12" md="3">
        <div class="cron-wrap">
          <VTextField
            :model-value="cronText"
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
                  :model-value="cronValue5"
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
      <VCol cols="12" md="4">
        <VSelect
          v-model="form.clean_mode"
          label="清理模式"
          :items="[
            { title: '自动清理（扫描后直接删除低优先级版本）', value: 'auto' },
            { title: '手动清理（在详情页确认后点击清理）', value: 'manual' },
          ]"
          hide-details
        />
      </VCol>
      <VCol cols="12" md="4">
        <VSwitch v-model="form.show_sidebar_nav" label="在侧边栏“整理”下显示插件入口" hide-details />
      </VCol>
      <VCol cols="12" md="2">
        <VSwitch v-model="form.delete_loser_torrent" label="清理淘汰版本源文件" hide-details />
      </VCol>
      <VCol cols="12" md="2">
        <VSwitch v-model="form.delete_winner_source" label="清理保留版本源文件" hide-details />
      </VCol>
    </VRow>

    <!-- 原盘转封装插件记录：单独一行，说明文字较长，避免挤压同排开关 -->
    <VRow class="mt-2">
      <VCol cols="12">
        <VSwitch
          v-model="form.read_remux_records"
          label="读取原盘转封装插件（BDmvRemuxer）的记录"
          density="comfortable"
          hide-details
        />
        <div class="text-caption text-medium-emphasis ml-1 mt-1">
          开启后读取「原盘转封装」插件已完成任务的记录，用于两件事：<br>
          1. 补全该版本的实际规格——杜比视界 Profile、HDR 范围、最佳音轨、时长，这些信息目录名和下载记录里常常没有；<br>
          2. 把它转封装产出的成品 MKV 排除在重复比对之外：这个文件是原盘的直拷产物，
          与原盘规格同源，原盘的去留由转封装插件自己决定，本插件不再判它重复，也不抢先清理源盘。<br>
          关闭或未安装该插件时本插件照常工作，只是上面两项信息缺失：判定改用下载/整理记录与实测探测。
          每次成功读取后会在本地保存一份记录快照，对方插件临时不可用时自动改用快照。
        </div>
      </VCol>
    </VRow>

    <!-- MKVToolNix（可选）：开关 + 状态 + 安装 -->
    <VRow class="mt-1">
      <VCol cols="12">
        <VCard variant="tonal" class="pa-3">
          <div class="d-flex align-center flex-wrap" style="gap: 8px;">
            <VSwitch
              v-model="form.enable_mkvtoolnix"
              label="启用 MKVToolNix（可选）"
              density="compact"
              hide-details
              inset
            />
            <VSpacer />
            <VChip v-if="form.enable_mkvtoolnix" size="small"
                   :color="mkvtoolnix.available ? 'success' : 'warning'" variant="tonal">
              {{ mkvtoolnix.available ? '已就绪' : '未安装' }}
            </VChip>
            <VChip v-else size="small" variant="tonal">仅用 ffprobe</VChip>
          </div>

          <div v-if="!form.enable_mkvtoolnix" class="text-caption text-medium-emphasis mt-2">
            未启用时只用 ffprobe 探测：编码、分辨率、码率、HDR 与 REMUX 判定都不受影响；
            <strong>但蓝光原盘的字幕与音轨语言识别不出来</strong>，
            CNSUB（中字）与国配相关规则层会缺一半依据，判定可能退化为“需人工确认”。
            需要区分中字/国配时再打开此开关。
          </div>
          <div v-else class="text-caption mt-2">
            <div class="font-weight-medium mb-1">作用（不装也能用，但字幕与音轨语言会缺）</div>
            <div>· <strong>蓝光 m2ts 的轨道语言</strong>：ffprobe 不解析蓝光 PMT 语言描述符（实测语言字段全为空），
              只有 mkvmerge 能读出 <code>sub chi</code>、<code>dts hd ma chi</code> 这类信息。</div>
            <div>· 拿不到语言时，规则组里的 CNSUB（中字）、SPECSUB（特效字幕）与国配层都无法判定，
              带有中字的版本可能被当作“无中字”处理。</div>
            <div class="mt-1 text-medium-emphasis">
              当前版本：{{ mkvtoolnix.version || '未安装' }}
            </div>
            <div v-if="mkvtoolnix.hint" class="text-warning mt-1">{{ mkvtoolnix.hint }}</div>
          </div>

          <template v-if="form.enable_mkvtoolnix">
            <VTextField
              v-model="form.mkvtoolnix_dir"
              label="MKVToolNix 安装目录"
              density="compact"
              hide-details
              placeholder="/config/tools/mkvtoolnix"
              class="mt-3"
              @blur="refreshMkvToolnix"
            />
            <div class="text-caption text-medium-emphasis mt-1">
              默认 <code>/config/tools/mkvtoolnix</code>（持久化目录，容器重建不丢）。改到其它位置后请点「刷新状态」确认识别；
              在线安装与离线解包都会装到这里。改成其他路径需先保存设置才会生效。
            </div>
            <div class="d-flex flex-wrap align-center mt-2" style="gap: 8px;">
              <VBtn v-if="mkvtoolnix.x86_64" size="small" color="primary" variant="flat"
                    prepend-icon="mdi-download" :loading="mkvtoolnixLoading"
                    @click="doInstallMkvToolnix('online')">在线安装</VBtn>
              <VBtn size="small" variant="tonal" prepend-icon="mdi-package-variant"
                    :loading="mkvtoolnixLoading"
                    @click="doInstallMkvToolnix('offline')">从安装目录解包安装</VBtn>
              <VBtn size="small" variant="text" prepend-icon="mdi-refresh" @click="refreshMkvToolnix">刷新状态</VBtn>
            </div>
            <VAlert v-if="mkvtoolnixMessage" type="info" variant="tonal" density="compact" class="mt-2">
              {{ mkvtoolnixMessage }}
            </VAlert>
            <VExpansionPanels variant="accordion" flat class="mt-2">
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
          </template>
        </VCard>
      </VCol>
    </VRow>

    <!-- 冗余 NFO 清理：说明较长，单独占一行 -->
    <VRow class="mt-1">
      <VCol cols="12">
        <VSwitch
          v-model="form.clean_orphan_nfo"
          label="扫描时删除没有对应视频的冗余 NFO"
          density="comfortable"
          hide-details
        />
        <div class="text-caption text-medium-emphasis ml-1 mt-1">
          同一部电影换版本后，旧版本的 NFO 常留在目录里，例如目录中已有
          <code>下水道 (1957).mkv</code>，旁边还躺着 <code>下水道 (1957) 1080p PCM.nfo</code>。
          这类文件已经不对应任何视频，却会让按文件名识别版本的插件误以为存在第二个版本，
          从而出现“重复”误报。<br>
          开启后，每次扫描会检查每个电影目录：以正片文件名为基准，把“去掉 1080p/2160p、H.265、
          DTSHD-MA、TrueHD、Atmos 等规格后缀后与正片同名”的多余 NFO 视为残留并删除。<br>
          保护规则：与正片同名的 NFO 始终保留；目录里没有任何正片、或只有原盘结构时不做处理；
          无关的 NFO（片名不同）不会被删除；字幕与图片一律不动。<br>
          默认关闭。开启后删除不可撤销，建议先手动核对几个目录再决定是否常开。
        </div>
      </VCol>
    </VRow>

    <VAlert v-if="loadError" type="error" variant="tonal" class="mt-3" density="compact">{{ loadError }}</VAlert>
    <VAlert type="info" variant="tonal" class="mt-3" density="compact">
      每个映射组把「设定-规则-优先级规则组」里的一个规则组与「设定-目录」里的一个媒体库目录绑定；
      同一部电影的原盘（BDMV 原盘目录或 ISO 镜像）与单文件按该规则组层级比对。
      规则组或目录变化后重新打开本页即可看到最新选项。
    </VAlert>
    <VAlert type="info" variant="tonal" class="mt-2" density="compact">
      实时监控：MoviePilot 整理完成后立即检查该电影目录是否同时存在原盘（含 ISO 镜像）与单文件，
      并每分钟扫描映射组目录中刚有写入变化的电影目录兜底。只检查单个目录，不会触发全库扫描；
      监控到重复后通知沿用「扫描完成」与「自动/手动整理完成」模板。
    </VAlert>

    <VCard variant="tonal" class="mt-3">
      <VCardTitle class="text-subtitle-1 d-flex align-center">
        规则组 ↔ 媒体库目录 映射
        <VSpacer />
        <span class="text-caption">共 {{ mappingCount }} 组</span>
      </VCardTitle>
      <VCardText>
        <VRow v-for="(row, index) in form.mappings" :key="index" align="center">
          <VCol cols="12" md="2">
            <VSwitch v-model="row.enabled" label="启用" hide-details density="compact" />
          </VCol>
          <VCol cols="12" md="5">
            <VSelect
              v-model="row.rule_group"
              label="优先级规则组"
              :items="ruleGroups"
              clearable
              density="compact"
              hide-details
            />
          </VCol>
          <VCol cols="12" md="4">
            <VSelect
              v-model="row.media_directory"
              label="媒体库目录"
              :items="libraries"
              clearable
              density="compact"
              hide-details
            />
          </VCol>
          <VCol cols="12" md="1">
            <VBtn icon="mdi-delete" variant="text" color="error" size="small" @click="removeMapping(index)" />
          </VCol>
        </VRow>
        <VAlert v-if="!mappingCount" type="warning" variant="tonal" density="compact" class="mt-2">
          尚未配置映射组：点击“生成映射组”按现有电影类媒体库目录生成。
        </VAlert>
      </VCardText>
    </VCard>

    <VRow class="mt-2">
      <VCol cols="12" md="3">
        <VBtn block color="primary" variant="tonal" prepend-icon="mdi-plus" @click="addMapping">添加映射组</VBtn>
      </VCol>
      <VCol cols="12" md="3">
        <VBtn block color="secondary" variant="tonal" prepend-icon="mdi-auto-fix" @click="generateMappings">
          生成映射组
        </VBtn>
      </VCol>
      <VCol cols="12" md="3">
        <VBtn block color="secondary" variant="outlined" prepend-icon="mdi-link-variant" @click="applyMappings">
          应用映射组
        </VBtn>
      </VCol>
      <VCol cols="12" md="3">
        <VBtn block color="success" variant="flat" prepend-icon="mdi-content-save" @click="saveAllSettings">
          保存设置
        </VBtn>
      </VCol>
    </VRow>
    <div class="text-caption text-medium-emphasis mt-1">
      “应用映射组”只提交映射组表格；其余开关、清理模式、周期与排除路径请用“保存设置”一并保存。
    </div>

    <VRow class="mt-2">
      <VCol cols="12">
        <VTextarea v-model="form.exclude_paths" label="排除路径" rows="2" placeholder="每行一个目录" hide-details />
      </VCol>
    </VRow>
  </VForm>
</template>

<style scoped>
/* 设置面板上下留白加宽，避免首行开关与底部排除路径贴边 */
.mdl-config {
  padding: 24px 8px 32px;
}

.mdl-config > :first-child {
  margin-top: 4px;
}

.cron-wrap {
  min-width: 220px;
}

.cron-panel {
  overflow-x: auto;
}

.mdl-config :deep(.v-input--density-comfortable) {
  min-height: 48px;
}

.mdl-config :deep(.v-textarea textarea) {
  min-height: 84px;
}
</style>
