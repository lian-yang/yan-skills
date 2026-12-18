// Technical sample for yan-motion: 16 s, 8 bars at 120 BPM, with sound.
// It exists to prove the pipeline (render, score, review) and to show the patterns this skill
// relies on. It is not a look to keep: the colours and the type here are placeholders.
//
//   MOS_NO_UPDATE_CHECK=1 mos render video.tsx -cfr -bitrate 12M -audio-bitrate 192k -o out/sample.mp4
//
// The sound is rendered by `om sound` in ../sound-score and copied to assets/sound.wav.
// Without that file the film renders silent, which is fine while laying out the picture.

import { Audio, Box, Path, Row, Stack, Text, clamp, defineVideo, ease, loadSound } from "motionscript"

// ───────────────────────── clock ─────────────────────────
// 120 BPM: a beat is 0.5 s, a bar is 2 s, the film is 8 bars. The cuts sit on bar lines.
const FPS = 60
const TOTAL = 16
const T = {
  dive: 3.5, // the camera dives into the zero and the cut lands at 4.0
  zero: 4.0,
  push: 6.0, // page push: the zero page leaves, the rows page arrives at 6.45
  rows: [6.5, 7.5, 8.5], // one row every two beats
  note: 10.5, // a late arrival, so the hold is not dead
  stop: 12.0, // hard cut: one line, then a bar of stillness
  drop: 14.0, // hard cut, with the drop
  cta: 14.5,
}
const PUSH = 0.45
// A dive that ends in a cut has to arrive one frame before the cut: an accelerating ease covers
// its last fifth of distance in the last few frames, and that would pop on the cut. The length
// of the dive follows from when it starts and where the cut is; a fixed one leaves a dead hold.
const DIVE = T.zero - T.dive - 1 / FPS

// ───────────────────────── motion ─────────────────────────
const OUT = ease.cubicBezier(0.22, 1, 0.36, 1) // entrances decelerate
const IN = ease.cubicBezier(0.6, 0, 0.9, 0.4) // exits and the dive accelerate
const prog = (t: number, start: number, dur: number, e: (x: number) => number = OUT) =>
  e(clamp((t - start) / dur, 0, 1))
// The slow camera push every held page has: `amount` of zoom over `dur` seconds.
const slow = (t: number, from: number, dur: number, amount = 0.05) => 1 + amount * clamp((t - from) / dur, 0, 1)
// The slow push of the poster stops growing when the dive starts, and the next page inherits its
// value at the cut, so the glyph is the same size on both sides. A push that kept growing through
// the dive would multiply the zoom, and the cut would show.
const PUSH_AT_CUT = 1.05
const posterPush = (t: number) => 1 + (PUSH_AT_CUT - 1) * clamp(t / T.dive, 0, 1)
const zeroPush = (t: number) => PUSH_AT_CUT + 0.03 * clamp((t - T.zero) / 2, 0, 1)
// Text typed out character by character.
const typed = (t: number, start: number, dur: number, text: string) =>
  text.slice(0, Math.ceil(clamp((t - start) / dur, 0, 1) * text.length))

// ───────────────────────── look ─────────────────────────
const C = {
  paper: "#F1F3F4",
  card: "#FFFFFF",
  ink: "#202124",
  mute: "#5F6368",
  line: "#DADCE0",
  blue: "#1A73E8",
  red: "#D93025",
  green: "#1E8E3E",
  dark: "#202124",
  darkText: "#E8EAED",
}
const F = { display: "Helvetica", mono: "Menlo" }
const M = 64 // side margin
const W = 960 - M * 2

// ───────────────────────── props ─────────────────────────
// Everything a viewer could question is a prop: change one value, re-render.
type Props = { cta: string; rows: string[] }
const DEFAULTS: Props = { cta: "yan-motion", rows: ["poster frame", "matched dive", "cut on the drop"] }

// Assets load relative to this file. `safe` keeps a missing file from stopping a silent layout pass.
function safe<T>(load: () => T): T | null {
  try {
    return load()
  } catch {
    return null
  }
}
const SOUND = safe(() => loadSound("assets/sound.wav"))

// ───────────────────────── primitives ─────────────────────────
// Only Box, Path, Text and Image: Canvas draws nothing under a transformed parent, and every page here is one.

// Each scene paints its own page so pages can be pushed around.
function Page({ dark, x, y, push = 1, children }: { dark?: boolean; x?: number; y?: number; push?: number; children?: any }) {
  return (
    <Stack position="absolute" left={0} top={0} width={960} height={540} x={x ?? 0} y={y ?? 0}>
      <Box position="absolute" left={0} top={0} width={960} height={540} background={dark ? C.dark : C.paper} />
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={push} origin={[0.5, 0.5]}>
        {children}
      </Stack>
    </Stack>
  )
}

// One line rising out of a mask.
function Reveal({ x, y, w, size, p, children, color = C.ink }: { x: number; y: number; w: number; size: number; p: number; children: string; color?: string }) {
  const h = Math.round(size * 1.2)
  return (
    <Box position="absolute" left={x} top={y} width={w} height={h} overflow="clip">
      <Text
        position="absolute"
        left={0}
        top={0}
        fontFamily={F.display}
        fontSize={size}
        fontWeight="bold"
        color={color}
        letterSpacing={-0.4}
        lineHeight={1.16}
        noWrap
        y={h * 1.25 * (1 - p)}
      >
        {children}
      </Text>
    </Box>
  )
}

// The zero the camera dives through. It is drawn by this one function on both sides of the cut,
// inside a Stack scaled about ZERO, so the last frame before the cut and the first after it match.
// ZERO is the centre of the glyph as drawn (measured on a still with `review.py bbox`): changing
// the font or the size moves it, and it has to be measured again.
const ZERO = { x: 640, y: 250, size: 200, dx: -55, dy: -85 }
const ZOOM = 1.6
function ZeroGlyph() {
  return (
    <Text
      position="absolute"
      left={ZERO.x + ZERO.dx}
      top={ZERO.y + ZERO.dy}
      fontFamily={F.display}
      fontSize={ZERO.size}
      fontWeight="bold"
      color={C.ink}
      lineHeight={1}
      noWrap
    >
      0
    </Text>
  )
}

// ───────────────────────── S1 · poster (0–4.0) ─────────────────────────
function Poster({ t }: { t: number }) {
  const dive = prog(t, T.dive, DIVE, IN)
  return (
    <Page push={posterPush(t)}>
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={1 + ZOOM * dive} origin={[ZERO.x / 960, ZERO.y / 540]}>
        {/* the copy leaves first, so only the zero is on screen when the camera reaches it */}
        <Stack position="absolute" left={0} top={0} width={960} height={540} opacity={1 - prog(t, T.dive, 0.12, IN)}>
          <Path position="absolute" left={M} top={96} d="M0 0 L120 0" width={120} height={4} stroke={C.blue} strokeWidth={4} trim={prog(t, 0, 0.5)} />
          <Reveal x={M} y={120} w={450} size={46} p={1}>
            Technical sample.
          </Reveal>
          <Reveal x={M} y={175} w={450} size={46} p={1}>
            Sixteen seconds,
          </Reveal>
          <Reveal x={M} y={230} w={450} size={46} p={1}>
            with sound.
          </Reveal>
          {[0, 1, 2, 3].map((i) => {
            const p = prog(t, 1.5 + i * 0.5, 0.4)
            return (
              <Box
                key={i}
                position="absolute"
                left={M + (i % 2) * 214 - 40 * (1 - p)}
                top={330 + Math.floor(i / 2) * 50}
                width={200}
                height={40}
                radius={8}
                background={C.card}
                border={`1px solid ${C.line}`}
                opacity={p}
              >
                <Row width="100%" height="100%" paddingX={12} gap={10} align="center">
                  <Box size={7} radius={4} background={C.green} />
                  <Text fontFamily={F.mono} fontSize={13} color={C.mute} noWrap>
                    {["frame 0", "bar grid", "dive", "drop"][i]}
                  </Text>
                </Row>
              </Box>
            )
          })}
        </Stack>

        {/* the card turns to paper as the camera dives into it */}
        <Box position="absolute" left={540} top={110} width={200} height={280} radius={14} background={C.card}>
          <Box position="absolute" left={0} top={0} width={200} height={280} radius={14} background={C.paper} opacity={dive} />
        </Box>
        <ZeroGlyph />
      </Stack>
    </Page>
  )
}

// ───────────────────────── S2 · the zero, close (4.0–6.45) ─────────────────────────
function Zero({ t, x }: { t: number; x: number }) {
  const line = prog(t, T.zero, 0.45)
  return (
    <Page x={x} push={zeroPush(t)}>
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={1 + ZOOM} origin={[ZERO.x / 960, ZERO.y / 540]}>
        <ZeroGlyph />
      </Stack>
      <Path position="absolute" left={ZERO.x + 150} top={ZERO.y - 2} d="M0 0 L106 0" width={110} height={4} stroke={C.blue} strokeWidth={4} strokeCap="round" trim={line} />
      <Reveal x={M} y={196} w={380} size={40} p={prog(t, T.zero, 0.5)}>
        The pipeline works:
      </Reveal>
      <Reveal x={M} y={242} w={380} size={40} p={prog(t, T.zero + 0.1, 0.5)}>
        picture, score, sync.
      </Reveal>
    </Page>
  )
}

// ───────────────────────── S3 · rows (6.0–12.0) ─────────────────────────
function Rows({ t, x, props }: { t: number; x: number; props: Props }) {
  return (
    <Page x={x} push={slow(t, 6, 6)}>
      <Reveal x={M} y={84} w={W} size={40} p={prog(t, T.push + 0.1, 0.5)}>
        What this sample shows.
      </Reveal>
      {/* the outlines are on the page as it arrives, so it is never a blank sheet; each row lands
          in its outline on the beat and its chip turns green a moment later */}
      {props.rows.map((label, i) => {
        const p = prog(t, T.rows[i], 0.4)
        const ok = prog(t, T.rows[i] + 0.15, 0.2)
        return (
          <Stack key={label} position="absolute" left={M} top={170 + i * 84} width={W} height={68}>
            <Box position="absolute" left={0} top={0} width={W} height={68} radius={10} border={`1px solid ${C.line}`} />
            <Row
              position="absolute"
              left={0}
              top={0}
              width={W}
              height={68}
              radius={10}
              background={C.card}
              paddingX={20}
              align="center"
              justify="between"
              opacity={p}
              x={-40 * (1 - p)}
            >
              <Row gap={16} align="center">
                <Text fontFamily={F.mono} fontSize={13} color={C.mute} noWrap>
                  {String(i + 1).padStart(2, "0")}
                </Text>
                <Text fontFamily={F.display} fontSize={26} color={C.ink} noWrap>
                  {label}
                </Text>
              </Row>
              <Box padding={[5, 12]} radius={6} background={ok > 0.5 ? C.green : C.red}>
                <Text fontFamily={F.mono} fontSize={13} fontWeight="bold" color="#FFFFFF" noWrap>
                  {ok > 0.5 ? "ok" : "…"}
                </Text>
              </Box>
            </Row>
          </Stack>
        )
      })}
      <Text position="absolute" left={M} top={440} fontFamily={F.mono} fontSize={15} color={C.mute} noWrap opacity={prog(t, T.note, 0.4)}>
        {typed(t, T.note, 0.6, "$ review.py sync out/sample.mp4 4 12 14")}
      </Text>
    </Page>
  )
}

// ───────────────────────── S4 · the stop (12.0–14.0) ─────────────────────────
function Stop({ t }: { t: number }) {
  const land = prog(t, T.stop, 0.2)
  return (
    <Page dark>
      {/* the line is on the page on the frame of the cut and settles into place; a hard cut lands
          on a complete picture, not on the start of an entrance. Then nothing moves for a bar. */}
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={1.04 - 0.04 * land}>
        <Text
          position="absolute"
          left={0}
          top={229}
          width={960}
          fontFamily={F.display}
          fontSize={52}
          fontWeight="bold"
          color={C.darkText}
          letterSpacing={-0.4}
          lineHeight={1.16}
          textAlign="center"
          noWrap
        >
          Then everything stops.
        </Text>
      </Stack>
    </Page>
  )
}

// ───────────────────────── S5 · end card (14.0–16.0) ─────────────────────────
function End({ t, props }: { t: number; props: Props }) {
  const cta = prog(t, T.cta, 0.5)
  return (
    <Page push={slow(t, T.drop, 2, 0.04)}>
      {/* already complete on the cut: a hard cut lands on a poster, not on an entrance */}
      <Reveal x={M} y={150} w={W} size={54} p={1}>
        Rendered, scored, reviewed.
      </Reveal>
      <Box position="absolute" left={M} top={262} height={46} radius={23} background={C.ink} paddingX={20} y={16 * (1 - cta)} opacity={cta}>
        <Row width="100%" height="100%" align="center" gap={12}>
          <Box size={8} radius={4} background="#8AB4F8" />
          <Text fontFamily={F.mono} fontSize={15} fontWeight="bold" color="#FFFFFF" noWrap>
            {props.cta}
          </Text>
        </Row>
      </Box>
    </Page>
  )
}

// ───────────────────────── the film ─────────────────────────
export default defineVideo({
  width: 1920,
  height: 1080,
  fps: FPS,
  duration: `${TOTAL}s`,
  scale: 2,
  background: C.paper,
  // No defaultProps on purpose: in mos 0.1.2 a value passed with --props for a key that also
  // exists in defaultProps is not reliably read back. Merging in code keeps --props dependable.
  render(frame, raw) {
    const props: Props = { ...DEFAULTS, ...(raw as Partial<Props>) }
    const t = frame.exact / FPS

    const layers: any[] = []
    if (t < T.zero) layers.push(<Poster t={t} />)
    if (t >= T.zero && t < T.push + PUSH + 0.02) layers.push(<Zero t={t} x={-960 * prog(t, T.push, PUSH)} />)
    if (t >= T.push && t < T.stop) layers.push(<Rows t={t} x={960 * (1 - prog(t, T.push, PUSH))} props={props} />)
    if (t >= T.stop && t < T.drop) layers.push(<Stop t={t} />)
    if (t >= T.drop) layers.push(<End t={t} props={props} />)

    return (
      <Stack width="100%" height="100%" justify="start" align="start">
        {layers}
        {SOUND ? <Audio src={SOUND} /> : null}
      </Stack>
    )
  },
})
