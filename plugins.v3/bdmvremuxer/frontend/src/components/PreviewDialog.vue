<script setup>
import { computed, ref, watch } from 'vue'
import { loadPreview } from '../api.js'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  item: {
    type: Object,
    default: null,
  },
  api: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['update:modelValue', 'apply', 'start'])

const loading = ref(false)
const errorMessage = ref('')
const data = ref(null)
// 当前选择的播放列表与音轨
const chosenPlaylist = ref('')
const chosenAudio = ref([])
// 用户勾选的字幕序号
const chosenSubtitle = ref([])
// 用户是否手动改过字幕选择，改过之后不再用默认值覆盖
const subtitleTouched = ref(false)
const subtitleIndex = ref(0)
// 多盘：每张盘自己的选择（键为 disc_label / disc_number / 序号），与单盘字段同名
const discChoices = ref({})

const open = computed({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
})

const playlists = computed(() => (data.value && data.value.playlists) || [])
// 单盘的候选播放列表下拉选项：{title, value}，value 用 mpls 文件名。
// 带「已选中」= 自动判定结果；括号里「内容相同」= 指向同一段视频（不同菜单入口）。
const playlistItems = computed(() => playlists.value.map(pl => {
  const same = (pl.same_as && pl.same_as.length) ? `（内容相同：${pl.same_as.join(' / ')}）` : ''
  const marks = [
    pl.selected ? '已选中' : '',
    pl.mark_count ? `${pl.mark_count} 章` : '',
  ].filter(Boolean).join(' · ')
  const head = [pl.name, pl.duration].filter(Boolean).join(' · ')
  return {
    title: `${head}${marks ? ' · ' + marks : ''}${same}`,
    value: pl.name,
  }
}))
// 多盘合并：每张盘各自一份预览（播放列表/音轨/字幕），页面逐盘展示
const multiDisc = computed(() => !!(data.value && data.value.multi_disc && Array.isArray(data.value.discs)))
const discs = computed(() => (multiDisc.value ? (data.value.discs || []) : []))
const discChosenCount = computed(() => Object.keys(discChoices.value || {}).filter(key => (discChoices.value[key]?.audio_touched || discChoices.value[key]?.subtitle_touched || discChoices.value[key]?.playlist)).length)
const audioTracks = computed(() => (data.value && data.value.audio) || [])
const subtitleTracks = computed(() => (data.value && data.value.subtitle) || [])
const videoTracks = computed(() => (data.value && data.value.video) || [])
const warning = computed(() => (data.value && data.value.warning) || '')
// 语言来源：mkvmerge 能读到蓝光节目描述里的语言，ffmpeg 读不到时会有提示
const languageSource = computed(() => (data.value && data.value.language_source) || '')
// DVD 原盘说明：标题由多个 VOB 分卷拼成
const dvdNote = computed(() => (data.value && data.value.dvd_note) || '')
const audioUnknown = computed(() => audioTracks.value.length > 0 && audioTracks.value.every(t => !t.language_known))
const subtitleUnknown = computed(() => subtitleTracks.value.length > 0 && subtitleTracks.value.every(t => !t.language_known))
const dolbyVision = computed(() => (data.value && data.value.dolby_vision) || {})
// 杜比视界提示：双层 DV 会用 mkvmerge 合并 RPU，普通片源走 ffmpeg
const dvText = computed(() => {
  const dv = dolbyVision.value
  if (!dv || !dv.dual_layer) return ''
  const base = `${dv.label || 'Dolby Vision'}`
  return `双层杜比视界：基础层 ${dv.base_size} + 增强层 ${dv.enhancement_size}，将用 mkvmerge 合并 RPU（${base}）`
})

// 载入预览；切换播放列表或音轨后会重新探测
async function refresh(playlist) {
  if (!props.item || !props.item.id) return
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await loadPreview(props.item.id, {
      playlist: playlist || chosenPlaylist.value || '',
      audio_tracks: chosenAudio.value.length ? chosenAudio.value : null,
      subtitle_track: subtitleIndex.value,
    })
    data.value = result || null
    chosenPlaylist.value = (result && result.selected_playlist) || ''
    const keep = audioTracks.value.filter(track => track.keep).map(track => track.index)
    // 未手动选择时，以服务端返回的默认（全部保留）为初值
    if (!chosenAudio.value.length) chosenAudio.value = keep
    // 字幕同理：首次载入时默认勾选服务端判定保留的轨道
    if (!subtitleTouched.value) {
      chosenSubtitle.value = subtitleTracks.value.filter(track => track.keep).map(track => track.index)
    }
    if (multiDisc.value) initDiscChoices(result)
  } catch (err) {
    errorMessage.value = '加载预览失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
  }
}

// 盘的唯一键：disc_label 优先，其次碟号/序号
function discKey(disc, discIndex) {
  return String((disc && (disc.disc_label || disc.disc_number)) || (discIndex + 1))
}

// 用预览结果初始化每盘选择：已保存的逐盘选择优先，否则用服务端默认（keep 标记）
function initDiscChoices(result) {
  const next = {}
  const list = (result && result.discs) || []
  list.forEach((disc, index) => {
    const key = discKey(disc, index)
    const preview = disc.preview || {}
    const audioTracks = preview.audio || []
    const subtitleTracks = preview.subtitle || []
    const audioChosen = !!disc.audio_chosen
    const subtitleChosen = !!disc.subtitle_chosen
    // 自动（未手动指定播放列表）时留空：后端按该盘全部正片段（multi-part）封装；
    // 只有用户明确选过（disc.chosen_playlist 非空）才固定那一条
    next[key] = {
      playlist: disc.chosen_playlist || '',
      audio_tracks: audioChosen
        ? [...(disc.chosen_audio || [])]
        : audioTracks.filter(track => track.keep).map(track => track.index),
      subtitle_tracks: subtitleChosen
        ? [...(disc.chosen_subtitles || [])]
        : subtitleTracks.filter(track => track.keep).map(track => track.index),
      audio_touched: audioChosen,
      subtitle_touched: subtitleChosen,
    }
  })
  discChoices.value = next
}

// 多盘：该盘的播放列表下拉选项。第一项为“自动”（按该盘全部正片段封装），其后是单条播放列表
function discPlaylistOptions(disc) {
  const list = (disc && disc.preview && disc.preview.playlists) || []
  const auto = (disc && disc.auto_playlists) || []
  const autoTitle = auto.length
    ? `自动（正片 ${auto.length} 段：${auto.map(pl => pl.name).join(' + ')}）`
    : '自动（按该盘正片）'
  const options = [{ title: autoTitle, value: '' }]
  list.forEach(pl => {
    options.push({
      title: `${pl.name} · ${pl.duration || ''}${pl.mark_count ? ' · ' + pl.mark_count + ' 章' : ''}${pl.selected ? ' · 推荐' : ''}`,
      value: pl.name,
    })
  })
  return options
}

function discChoice(disc, discIndex) {
  const key = discKey(disc, discIndex)
  if (!discChoices.value[key]) {
    discChoices.value[key] = { playlist: '', audio_tracks: [], subtitle_tracks: [], audio_touched: false, subtitle_touched: false }
  }
  return discChoices.value[key]
}

// 多盘：某一盘切换播放列表后只重新探测该盘，保留其它盘的选择
async function onDiscPlaylistChange(disc, discIndex, value) {
  if (!props.item || !props.item.id) return
  const key = discKey(disc, discIndex)
  const current = { ...(discChoices.value[key] || {}) }
  current.playlist = value
  current.audio_tracks = []
  current.subtitle_tracks = []
  current.audio_touched = false
  current.subtitle_touched = false
  const next = { ...discChoices.value, [key]: current }
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await loadPreview(props.item.id, { disc: key, playlist: value, choices: snapshotDiscChoices(next) })
    data.value = result || null
    if (multiDisc.value) initDiscChoices(result)
  } catch (err) {
    errorMessage.value = '加载预览失败：' + (err && err.message ? err.message : err)
  } finally {
    loading.value = false
  }
}

function toggleDiscAudio(disc, discIndex, index) {
  const choice = discChoice(disc, discIndex)
  const list = [...(choice.audio_tracks || [])]
  const pos = list.indexOf(index)
  if (pos >= 0) list.splice(pos, 1)
  else list.push(index)
  choice.audio_tracks = list
  choice.audio_touched = true
  discChoices.value = { ...discChoices.value }
}

function toggleDiscSubtitle(disc, discIndex, index) {
  const choice = discChoice(disc, discIndex)
  const list = [...(choice.subtitle_tracks || [])]
  const pos = list.indexOf(index)
  if (pos >= 0) list.splice(pos, 1)
  else list.push(index)
  choice.subtitle_tracks = list
  choice.subtitle_touched = true
  discChoices.value = { ...discChoices.value }
}

// 把每盘选择转成提交给后端的 choices（playlist/audio_tracks/subtitle_tracks）
function snapshotDiscChoices(source) {
  const out = {}
  const discsList = discs.value || []
  discsList.forEach((disc, index) => {
    const key = discKey(disc, index)
    const current = source ? source[key] : (discChoices.value[key] || {})
    if (!current) return
    const row = {}
    if (current.playlist) row.playlist = current.playlist
    if (current.audio_touched || (current.audio_tracks || []).length) row.audio_tracks = [...(current.audio_tracks || [])].sort((a, b) => a - b)
    if (current.subtitle_touched || (current.subtitle_tracks || []).length) row.subtitle_tracks = [...(current.subtitle_tracks || [])].sort((a, b) => a - b)
    out[key] = row
  })
  return out
}

// 组装提交给列表页的选择：单盘沿用原字段，多盘额外带 discs（每盘选择）
function buildChoice() {
  const base = {
    id: props.item && props.item.id,
    playlist: multiDisc.value ? '' : chosenPlaylist.value,
    audio_tracks: multiDisc.value ? [] : [...chosenAudio.value].sort((a, b) => a - b),
    subtitle_tracks: multiDisc.value ? [] : [...chosenSubtitle.value].sort((a, b) => a - b),
  }
  if (multiDisc.value) base.discs = snapshotDiscChoices()
  return base
}

// 播放列表选择变化后重新探测该播放列表的轨道
function onPlaylistChange(value) {
  chosenPlaylist.value = value
  chosenAudio.value = []
  refresh(value)
}

// 字幕勾选
function toggleSubtitle(index) {
  const list = [...chosenSubtitle.value]
  const position = list.indexOf(index)
  if (position >= 0) list.splice(position, 1)
  else list.push(index)
  chosenSubtitle.value = list
  subtitleTouched.value = true
}

// 音轨勾选
function toggleAudio(index) {
  const list = [...chosenAudio.value]
  const position = list.indexOf(index)
  if (position >= 0) list.splice(position, 1)
  else list.push(index)
  chosenAudio.value = list
}

// 应用选择：回传给列表页，整理时按此执行
// 应用当前选择并立即开始整理这一部
function startNow() {
  emit('start', buildChoice())
  open.value = false
}

function apply() {
  emit('apply', buildChoice())
  open.value = false
}

watch(
  () => [props.modelValue, props.item && props.item.id],
  ([visible, id]) => {
    if (!visible || !id) return
    data.value = null
    chosenPlaylist.value = ''
    chosenAudio.value = []
    chosenSubtitle.value = []
    subtitleTouched.value = false
    subtitleIndex.value = 0
    discChoices.value = {}
    refresh('')
  },
)
</script>

<template>
  <VDialog v-model="open" max-width="900" scrollable>
    <VCard>
      <VCardTitle class="d-flex align-center">
        原盘预览
        <VSpacer />
        <VBtn icon="mdi-close" variant="text" size="small" @click="open = false" />
      </VCardTitle>
      <VCardSubtitle v-if="item" class="text-caption">
        {{ item.display_title }} · {{ item.size_text }}
      </VCardSubtitle>
      <VDivider />
      <VCardText>
        <VAlert v-if="errorMessage" type="error" variant="tonal" density="compact" class="mb-2">
          {{ errorMessage }}
        </VAlert>
        <VAlert v-if="dvText" type="info" variant="tonal" density="compact" class="mb-2">
          {{ dvText }}
        </VAlert>
        <VAlert v-if="warning" type="warning" variant="tonal" density="compact" class="mb-2">
          {{ warning }}
        </VAlert>

        <!-- 多盘：逐盘选择播放列表、音轨与字幕；封装时按盘顺序拼成一个 MKV -->
        <template v-if="multiDisc">
          <VAlert type="info" variant="tonal" density="compact" class="mb-2">
            该影片为多盘合并（{{ discs.length }} 张盘）：整理时会把各盘正片按顺序拼成一个 MKV，章节按「上 / 中 / 下」篇章组织；可为每张盘分别选择播放列表、要保留的音轨与字幕。
          </VAlert>
          <div v-for="(disc, discIndex) in discs" :key="discKey(disc, discIndex)" class="disc-block mb-3">
            <div class="disc-block-head">
              <VIcon icon="mdi-disc" size="16" class="me-1" />
              <span class="text-subtitle-2">{{ disc.disc_label || ('Disc ' + (disc.disc_number || discIndex + 1)) }}</span>
              <span v-if="disc.parts && disc.parts.length" class="text-caption text-medium-emphasis ms-2">{{ disc.parts.length }} 段正片</span>
              <span v-if="disc.duration" class="text-caption text-medium-emphasis ms-2">{{ Math.round(disc.duration / 60) }} 分钟</span>
              <VSpacer />
              <span class="text-caption text-medium-emphasis">{{ disc.image_path || disc.preview?.disc_dir || disc.disc_dir }}</span>
            </div>
            <div v-if="disc.preview_error" class="text-caption text-error mb-1">{{ disc.preview_error }}</div>
            <template v-else>
              <!-- 播放列表选择 -->
              <div class="text-caption text-medium-emphasis mb-1">候选播放列表</div>
              <template v-if="(disc.preview && disc.preview.playlists || []).length">
                <VSelect
                  :model-value="discChoice(disc, discIndex).playlist"
                  :items="discPlaylistOptions(disc)"
                  label="整理时使用的播放列表"
                  density="compact"
                  hide-details
                  class="mb-2"
                  @update:model-value="(v) => onDiscPlaylistChange(disc, discIndex, v)"
                />
              </template>
              <div v-else class="text-caption text-medium-emphasis mb-2">{{ (disc.preview && disc.preview.warning) || '无候选播放列表' }}</div>
              <div v-if="!discChoice(disc, discIndex).playlist && (disc.auto_playlists || []).length" class="text-caption text-success mb-2">
                自动：将封装该盘 {{ (disc.auto_playlists || []).length }} 段正片
                <span v-for="pl in disc.auto_playlists" :key="'ap-' + pl.name" class="ms-1">{{ pl.name }}（{{ pl.duration }}）</span>
              </div>

              <!-- 音轨勾选 -->
              <div class="text-caption text-medium-emphasis mb-1">音轨（勾选要保留的，{{ (disc.preview && disc.preview.audio || []).length }} 条）</div>
              <VAlert v-if="!(disc.preview && disc.preview.audio || []).length" type="info" variant="tonal" density="compact" class="mb-2">
                未读取到音轨信息
              </VAlert>
              <template v-else>
                <VCheckboxBtn
                  v-for="track in (disc.preview.audio || [])"
                  :key="'da-' + track.index"
                  :model-value="discChoice(disc, discIndex).audio_tracks.includes(track.index)"
                  :label="track.label"
                  hide-details
                  density="compact"
                  class="d-block mb-1"
                  @update:model-value="toggleDiscAudio(disc, discIndex, track.index)"
                />
              </template>

              <!-- 字幕勾选 -->
              <div class="text-caption text-medium-emphasis mb-1 mt-2">字幕（勾选要保留的，{{ (disc.preview && disc.preview.subtitle || []).length }} 条）</div>
              <VAlert v-if="!(disc.preview && disc.preview.subtitle || []).length" type="info" variant="tonal" density="compact">
                该片段没有字幕轨，可考虑使用外挂字幕
              </VAlert>
              <template v-else>
                <VCheckboxBtn
                  v-for="track in (disc.preview.subtitle || [])"
                  :key="'ds-' + track.index"
                  :model-value="discChoice(disc, discIndex).subtitle_tracks.includes(track.index)"
                  :label="track.label"
                  hide-details
                  density="compact"
                  class="d-block mb-1"
                  @update:model-value="toggleDiscSubtitle(disc, discIndex, track.index)"
                />
                <div class="text-caption text-medium-emphasis mt-1">
                  一条都不选则输出不含字幕；图形字幕（PGS）会原样搬进 MKV。
                </div>
              </template>
            </template>
          </div>
        </template>

        <template v-if="!multiDisc">
        <div class="text-subtitle-2 mb-1">候选播放列表</div>
        <VSelect
          :model-value="chosenPlaylist"
          :items="playlistItems"
          label="整理时使用的播放列表"
          density="compact"
          hide-details
          class="mb-2"
          @update:model-value="onPlaylistChange"
        />
        <div class="text-caption text-medium-emphasis mb-3">
          时长最长的通常就是正片；带“已选中”标记的是自动判定结果。括号里提示“内容相同”的条目指向同一段视频（不同菜单入口），选任一条结果一致。切换后会重新读取该播放列表的音轨与字幕。
        </div>

        <div class="text-subtitle-2 mb-1">视频</div>
        <div class="text-caption mb-3">
          <span v-for="track in videoTracks" :key="`v-${track.index}`" class="me-3">{{ track.label }}</span>
          <span v-if="!videoTracks.length" class="text-medium-emphasis">无</span>
        </div>

        <VAlert v-if="dvdNote" type="info" variant="tonal" density="compact" class="mb-2">
          {{ dvdNote }}
        </VAlert>
        <VAlert v-if="languageSource" type="success" variant="tonal" density="compact" class="mb-2">
          语言来自原盘节目描述（mkvmerge）：音轨与字幕的语言、声道均按实际播放列表读取。
        </VAlert>
        <VAlert v-else-if="audioUnknown || subtitleUnknown" type="info" variant="tonal" density="compact" class="mb-2">
          原盘没有写入可识别的语言标记（或未安装 mkvmerge），语言显示为“未标注”。可先全部保留，播放器里再切换。
        </VAlert>

        <div class="text-subtitle-2 mb-1">音轨（勾选要保留的）</div>
        <VAlert v-if="!audioTracks.length" type="info" variant="tonal" density="compact" class="mb-2">
          未读取到音轨信息
        </VAlert>
        <template v-else>
          <VCheckboxBtn
            v-for="track in audioTracks"
            :key="`a-${track.index}`"
            :model-value="chosenAudio.includes(track.index)"
            :label="track.label"
            hide-details
            density="compact"
            class="d-block mb-1"
            @update:model-value="toggleAudio(track.index)"
          />
        </template>

        <div class="text-subtitle-2 mb-1 mt-3">字幕（勾选要保留的）</div>
        <VAlert v-if="!subtitleTracks.length" type="info" variant="tonal" density="compact">
          该片段没有字幕轨，可考虑使用外挂字幕
        </VAlert>
        <template v-else>
          <VCheckboxBtn
            v-for="track in subtitleTracks"
            :key="`s-${track.index}`"
            :model-value="chosenSubtitle.includes(track.index)"
            :label="track.label"
            hide-details
            density="compact"
            class="d-block mb-1"
            @update:model-value="toggleSubtitle(track.index)"
          />
          <div class="text-caption text-medium-emphasis mt-1">
            一条都不选则输出不含字幕；图形字幕（PGS）会原样搬进 MKV。
          </div>
        </template>
        </template>
      </VCardText>
      <VDivider />
      <VCardActions>
        <template v-if="!multiDisc">
          <VChip size="small" variant="tonal" class="me-2">已选音轨 {{ chosenAudio.length }}</VChip>
          <VChip size="small" variant="tonal">已选字幕 {{ chosenSubtitle.length }}</VChip>
        </template>
        <VChip v-else size="small" variant="tonal" class="me-2">多盘 {{ discs.length }} 张，已选择 {{ discChosenCount }} 张</VChip>
        <VSpacer />
        <VBtn variant="text" :loading="loading" prepend-icon="mdi-refresh" @click="refresh(chosenPlaylist)">
          重新读取
        </VBtn>
        <VBtn color="primary" variant="flat" prepend-icon="mdi-check" :loading="loading" @click="apply">
          应用选择
        </VBtn>
        <VBtn color="success" variant="flat" prepend-icon="mdi-play" :loading="loading" @click="startNow">
          开始整理
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
.disc-block { padding: 8px 10px; border-radius: 8px; background: rgba(var(--v-theme-on-surface), 0.05); }
.disc-block-head { display: flex; align-items: center; flex-wrap: wrap; margin-bottom: 6px; }
.disc-playlists { display: flex; flex-direction: column; gap: 2px; }
.disc-playlist-item { font-size: 0.78rem; }
.disc-tracks { display: flex; flex-direction: column; gap: 2px; }
</style>
