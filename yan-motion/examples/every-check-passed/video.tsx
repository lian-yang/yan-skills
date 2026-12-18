// 《Every check passed》 — a 56 s diagnostic case film.
// Render:  MOS_NO_UPDATE_CHECK=1 mos render video.tsx -o out/every-check-passed.mp4
// Direction, evidence ledger and shot list: DIRECTION.md

import {
  Audio,
  Box,
  Image,
  Path,
  Row,
  Stack,
  Text,
  clamp,
  defineVideo,
  ease,
  loadImage,
  loadSound,
  radialGradient,
} from "motionscript"

// ───────────────────────── clock ─────────────────────────
// 120 BPM: a beat is 0.5 s, a bar is 2 s, the film is 28 bars = 56 s.
// Every cut sits on a bar line; what happens inside a scene sits on a beat.
const FPS = 60
const TOTAL = 56
const T = {
  zoom: 3.5, // dive through the card's zero; lands on the next page
  zero: 4.0, // the sentence lands on the bar
  push1: 5.55, // page push: the zero → findings board (arrives at 6.0)
  chipA: 6.5,
  chipB: 7.5,
  copyA: 8.5,
  chipC: 11.5,
  copyB: 12.0,
  soft: 16.0, // cut: soft-404 close-up
  boardBack: 20.0, // cut: back to the board, the line that stops the film
  summary: 20.0,
  fixes: 22.0, // cut: dark terminal, the drop
  out1: 23.0,
  out2: 23.5,
  cmd2: 24.2,
  out3: 25.5,
  note: 26.0,
  result: 28.0, // page push: terminal → result
  ring: 29.0,
  line1: 29.5,
  line2: 30.5,
  chipD: 31.0,
  punch: 32.0,
  back: 34.0,
  loop: 36.0, // page push: result → the loop
  red: 37.0,
  flip: 37.5,
  checklist: 40.0, // page push: loop → checklist
  offer: 48.0, // page push: checklist → offer
  pillars: 49.0,
  end: 52.0,
}
const PUSH = 0.45
// A dive that ends in a cut has to arrive one frame before the cut: an accelerating ease
// covers its last fifth of distance in the last few frames, and that would pop on the cut.
const DIVE = 0.3 - 1 / FPS
// The four checks are typed three beats apart, so the last one lands with time to read the full list.
const CHECK = [T.checklist + 0.5, T.checklist + 2, T.checklist + 3.5, T.checklist + 5]

// ───────────────────────── motion ─────────────────────────
// Entrances decelerate (oil-motion-effect's expo-out); exits accelerate and are shorter.
const OUT = ease.cubicBezier(0.22, 1, 0.36, 1)
const IN = ease.cubicBezier(0.6, 0, 0.9, 0.4)
const prog = (t: number, start: number, dur: number, e: (x: number) => number = OUT) =>
  e(clamp((t - start) / dur, 0, 1))
const typed = (t: number, start: number, dur: number, text: string) =>
  text.slice(0, Math.ceil(clamp((t - start) / dur, 0, 1) * text.length))
const blink = (t: number) => (Math.floor(t * 5) % 2 === 0 ? 1 : 0)

// ───────────────────────── look ─────────────────────────
// Colours found in the material: Search Console's own neutrals, its data blue,
// and red / green used only as fail / pass.
const C = {
  paper: "#F1F3F4",
  card: "#FFFFFF",
  ink: "#202124",
  mute: "#5F6368",
  faint: "#BDC1C6",
  hair: "#DADCE0",
  line: "#E3E5E7",
  blue: "#1A73E8",
  red: "#D93025",
  green: "#1E8E3E",
  term: "#202124",
  termWin: "#2B2C2F",
  termText: "#E8EAED",
  termMute: "#9AA0A6",
  termGreen: "#34A853",
  termRed: "#F28B82",
}
const F = { display: "DIN Alternate", mono: "PT Mono" }
const M = 64 // side margin
const W = 960 - M * 2 // content width

const paperLight = radialGradient({
  stops: [
    ["rgba(255,255,255,0.8)", 0],
    ["rgba(255,255,255,0)", 1],
  ],
  center: [0.5, 0.1],
  radius: 1.1,
})
const termLight = radialGradient({
  stops: [
    ["rgba(255,255,255,0.07)", 0],
    ["rgba(255,255,255,0)", 1],
  ],
  center: [0.4, 0],
  radius: 1.2,
})
const CARD_SHADOW = { y: 12, blur: 34, color: "rgba(32,33,36,0.16)" }
const ROW_SHADOW = { y: 3, blur: 10, color: "rgba(32,33,36,0.06)" }

// ───────────────────────── props ─────────────────────────
// Everything a viewer might question lives here: change one value, re-render.
type Props = {
  domain: string
  beforeLabel: string
  beforeRead: string
  impressions: number
  clicks: number
  windowLabel: string
  screenshotDate: string
  queriesNote: string
  redirectNote: string
  cta: string
  pillars: string[]
}
const DEFAULTS: Props = {
  domain: "aigamepicks.dev",
  beforeLabel: "LAST 3 MONTHS",
  beforeRead: "read 17 Nov 2026",
  impressions: 968,
  clicks: 31,
  windowLabel: "NOV 15 – DEC 6, 2026",
  screenshotDate: "10 Dec 2026",
  queriesNote: "top 25 queries: none branded",
  redirectNote: "Now www and pages.dev answer 301.",
  cta: "github.com/lian-yang",
  pillars: ["Fixed scope", "Findings you can reproduce", "No ranking promises"],
}

// Assets. The soundtrack is scored in ../sound-score (huashu-motion) and mixed in by mos.
// The two Search Console images are real screenshots taken on the date in `screenshotDate`.
function safe<T>(load: () => T): T | null {
  try {
    return load()
  } catch {
    return null
  }
}
const SOUND = safe(() => loadSound("assets/sound.wav"))
const HOME = safe(() => loadImage("assets/home.png"))
const GSC_CARD = safe(() => loadImage("assets/gsc-perf-card.png"))
const GSC_TILE = safe(() => loadImage("assets/gsc-tile-968.png"))

// ───────────────────────── primitives ─────────────────────────
// Everything below is Box, Path, Text and Image only: Canvas does not draw
// under a transformed ancestor (a scaled or pushed page), and every scene is one.

// Each scene paints its own page so pages can be pushed around.
// `push` is the slow camera push every held page has; `origin` is what it pushes toward.
function Page({
  dark,
  x,
  y,
  push = 1,
  origin = [0.5, 0.5],
  children,
}: {
  dark?: boolean
  x?: number
  y?: number
  push?: number
  origin?: [number, number]
  children?: any
}) {
  return (
    <Stack position="absolute" left={0} top={0} width={960} height={540} x={x ?? 0} y={y ?? 0}>
      <Box position="absolute" left={0} top={0} width={960} height={540} background={dark ? C.term : C.paper} />
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={push} origin={origin}>
        {children}
      </Stack>
    </Stack>
  )
}
const slow = (t: number, from: number, dur: number, amount = 0.045) => 1 + amount * clamp((t - from) / dur, 0, 1)

// One line rising out of a mask.
function Reveal({
  x,
  y,
  w,
  size,
  p,
  children,
  weight = "bold",
  color = C.ink,
  spacing = -0.4,
}: {
  x: number
  y: number
  w: number
  size: number
  p: number
  children: string
  weight?: string
  color?: string
  spacing?: number
}) {
  const h = Math.round(size * 1.2)
  return (
    <Box position="absolute" left={x} top={y} width={w} height={h} overflow="clip">
      <Text
        position="absolute"
        left={0}
        top={0}
        fontFamily={F.display}
        fontSize={size}
        fontWeight={weight}
        color={color}
        letterSpacing={spacing}
        lineHeight={1.16}
        noWrap
        y={h * 1.25 * (1 - p)}
      >
        {children}
      </Text>
    </Box>
  )
}

function Note({
  x,
  y,
  w,
  size,
  p,
  children,
  color = C.ink,
  weight = "regular",
}: {
  x: number
  y: number
  w: number
  size: number
  p: number
  children: string
  color?: string
  weight?: string
}) {
  return (
    <Text
      position="absolute"
      left={x}
      top={y - 12 * p}
      width={w}
      fontFamily={F.display}
      fontSize={size}
      fontWeight={weight}
      color={color}
      lineHeight={1.2}
      opacity={p}
      noWrap
    >
      {children}
    </Text>
  )
}

type Tone = "red" | "green" | "blue" | "ink"
const toneColor = (tone: Tone, dark = false) =>
  tone === "red" ? (dark ? C.termRed : C.red) : tone === "green" ? (dark ? C.termGreen : C.green) : tone === "blue" ? C.blue : C.ink
// PT Mono at `size` is 0.6 em per character.
const chipW = (text: string, size: number) => Math.round(text.length * size * 0.6 + size * 1.6)

// A status chip: the film's recurring object. Absolutely positioned, transforms about its centre.
function Chip({
  x,
  y,
  tone,
  size = 13,
  scale = 1,
  opacity = 1,
  dark = false,
  children,
}: {
  x: number
  y: number
  tone: Tone
  size?: number
  scale?: number
  opacity?: number
  dark?: boolean
  children: string
}) {
  const onDark = dark && (tone === "red" || tone === "green")
  return (
    <Box
      position="absolute"
      left={x}
      top={y}
      padding={[Math.round(size * 0.42), Math.round(size * 0.8)]}
      radius={6}
      background={toneColor(tone, dark)}
      scale={scale}
      opacity={opacity}
    >
      <Text fontFamily={F.mono} fontSize={size} fontWeight="bold" color={onDark ? C.term : "#FFFFFF"} noWrap>
        {children}
      </Text>
    </Box>
  )
}

function Field({ x, y, w, h, children }: { x: number; y: number; w: number; h: number; children?: any }) {
  return (
    <Box
      position="absolute"
      left={x}
      top={y}
      width={w}
      height={h}
      radius={10}
      background={C.card}
      border={`1px solid ${C.line}`}
      shadow={ROW_SHADOW}
    >
      {children}
    </Box>
  )
}

// A mono request on the left, its status on the right. Coordinates are relative to the field.
function MonoLine({ y, left, right, rightColor = C.ink, size = 12 }: { y: number; left: string; right: string; rightColor?: string; size?: number }) {
  return (
    <>
      <Text position="absolute" left={16} top={y} fontFamily={F.mono} fontSize={size} color={C.ink} noWrap>
        {left}
      </Text>
      <Text position="absolute" right={16} top={y} fontFamily={F.mono} fontSize={size} fontWeight="bold" color={rightColor} noWrap>
        {right}
      </Text>
    </>
  )
}

// The report header: the film's spine. Left = what the case is, right = where we are.
function Rail({ t, domain, section, dark }: { t: number; domain: string; section: string; dark: boolean }) {
  const mute = dark ? C.termMute : C.mute
  return (
    <>
      <Box position="absolute" left={0} top={0} height={3} width={960 * clamp(t / TOTAL, 0, 1)} background={C.blue} />
      <Text position="absolute" left={M} top={26} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={mute} letterSpacing={1.2} noWrap>
        {`CASE · MY OWN SITE · ${domain}`}
      </Text>
      <Text position="absolute" right={M} top={26} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={mute} letterSpacing={1.2} noWrap>
        {section}
      </Text>
    </>
  )
}

// A reading that is live: a dot with a ring leaving it. On a flat line, "live and zero".
function Pulse({ x, y, t, r0 = 5.5, reach = 20 }: { x: number; y: number; t: number; r0?: number; reach?: number }) {
  const ring = (t * 0.75) % 1
  const r = r0 + ring * reach
  return (
    <>
      <Box position="absolute" left={x - r} top={y - r} width={r * 2} height={r * 2} radius={r} border={`2px solid rgba(26,115,232,${(1 - ring) * 0.45})`} />
      <Box position="absolute" left={x - r0} top={y - r0} width={r0 * 2} height={r0 * 2} radius={r0} background={C.blue} />
    </>
  )
}

// ───────────────────────── S1 · hook (0–3.8) ─────────────────────────
// Frame 0 is the poster. The camera pushes in, then dives through the card's zero
// and comes out on the next page without a visible cut: both zeros share a centre.
const ZERO_C = { x: 599.5, y: 213.25 }
const ZOOM = 1.925 // the card's zero grows to exactly the size of the zero it cuts to
function Hook({ t, props, zoom }: { t: number; props: Props; zoom: number }) {
  const push = 1 + 0.05 * clamp(t / 4, 0, 1)
  const dive = zoom / ZOOM
  const sub = prog(t, 1.5, 0.45)
  const checks: Array<[string, string]> = [
    ["GET /", "200"],
    ["/sitemap.xml", "200"],
    ["/robots.txt", "allow"],
    ["Googlebot UA", "200"],
  ]
  return (
    <Page>
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={push * (1 + zoom)} origin={[ZERO_C.x / 960, ZERO_C.y / 540]}>
        {/* the copy leaves first, so only the zero is on screen when the camera reaches it */}
        <Stack position="absolute" left={0} top={0} width={960} height={540} opacity={1 - prog(t, T.zoom, 0.12, IN)}>
        <Reveal x={M} y={140} w={470} size={56} p={1}>
          Three months.
        </Reveal>
        <Reveal x={M} y={204} w={470} size={56} p={1}>
          Zero impressions.
        </Reveal>
        <Note x={M} y={300} w={470} size={24} p={sub}>
          Every check passed.
        </Note>
        {checks.map(([label, value], i) => {
          const p = prog(t, 1.5 + i * 0.5, 0.4)
          const col = i % 2
          const ri = Math.floor(i / 2)
          return (
            <Box
              key={label}
              position="absolute"
              left={M + col * 240 - 40 * (1 - p)}
              top={346 + ri * 48}
              width={226}
              height={38}
              radius={8}
              background={C.card}
              border={`1px solid ${C.line}`}
              shadow={{ y: 2, blur: 8, color: "rgba(32,33,36,0.07)" }}
              opacity={p}
            >
              <Row width="100%" height="100%" paddingX={12} justify="between" align="center">
                <Row gap={8} align="center">
                  <Box size={7} radius={4} background={C.green} />
                  <Text fontFamily={F.mono} fontSize={12} color={C.mute} noWrap>
                    {label}
                  </Text>
                </Row>
                <Text fontFamily={F.mono} fontSize={13} fontWeight="bold" color={C.ink} noWrap>
                  {value}
                </Text>
              </Row>
            </Box>
          )
        })}
        </Stack>

        {/* the Performance card, flat at zero; it turns to paper as the camera dives into it */}
        <Box position="absolute" left={556} top={104} width={340} height={318} radius={14} background={C.card} shadow={{ y: 12, blur: 34, color: `rgba(32,33,36,${0.16 * (1 - dive)})` }}>
          <Box position="absolute" left={0} top={0} width={340} height={318} background={C.paper} opacity={dive} />
          <Text position="absolute" left={20} top={20} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.mute} letterSpacing={1} noWrap>
            SEARCH CONSOLE
          </Text>
          <Box position="absolute" right={18} top={14} padding={[3, 7]} radius={4} background="rgba(95,99,104,0.10)">
            <Text fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.mute} noWrap>
              {props.beforeLabel}
            </Text>
          </Box>
          <Text position="absolute" right={18} top={42} fontFamily={F.mono} fontSize={9} color={C.faint} noWrap>
            {props.beforeRead}
          </Text>
          <Text
            position="absolute"
            left={18}
            top={44}
            fontFamily={F.display}
            fontSize={112}
            fontWeight="bold"
            color={C.ink}
            lineHeight={1}
            letterSpacing={-3}
            fontFeatures="tnum"
            noWrap
          >
            0
          </Text>
          <Text position="absolute" left={100} top={118} fontFamily={F.display} fontSize={19} color={C.mute} noWrap>
            impressions
          </Text>
          <Text position="absolute" left={20} top={172} fontFamily={F.display} fontSize={17} color={C.mute} noWrap>
            0 clicks · avg position —
          </Text>
        </Box>

        {/* the chart inside the card: three months, flat at zero */}
        <Box position="absolute" left={588} top={352} width={282} height={1} background={C.hair} />
        <Path position="absolute" left={588} top={344.5} d="M0 0 L270 0" width={270} height={3} stroke={C.blue} strokeWidth={3} trim={prog(t, 0, 0.5)} />
        <Stack position="absolute" left={0} top={0} width={960} height={540} opacity={prog(t, 0.35, 0.2)}>
          <Pulse x={858} y={346} t={t} r0={5} reach={16} />
        </Stack>
        {[
          ["AUG", 583],
          ["SEP", 673],
          ["OCT", 763],
        ].map(([label, left]) => (
          <Text key={label} position="absolute" left={left} top={366} fontFamily={F.mono} fontSize={9} color={C.mute} noWrap>
            {label}
          </Text>
        ))}
        <Text position="absolute" right={960 - 863} top={366} fontFamily={F.mono} fontSize={9} color={C.mute} noWrap>
          NOV 17
        </Text>
      </Stack>
    </Page>
  )
}

// ───────────────────────── S2 · the zero, close (3.8–6.0) ─────────────────────────
function Zero({ t, x }: { t: number; x: number }) {
  const land = prog(t, T.zero - 0.2, 0.4)
  const line = prog(t, T.zero, 0.45)
  const dx = 712 + 168 * line
  return (
    <Page x={x}>
      <Text
        position="absolute"
        left={ZERO_C.x - 75.1}
        top={ZERO_C.y - 192.3}
        fontFamily={F.display}
        fontSize={330}
        fontWeight="bold"
        color={C.ink}
        lineHeight={1}
        letterSpacing={-10}
        scale={1.04 - 0.04 * land}
        origin={[0.43, 0.58]}
      >
        0
      </Text>
      <Path position="absolute" left={712} top={ZERO_C.y - 3} d="M0 0 L168 0" width={172} height={6} stroke={C.blue} strokeWidth={6} strokeCap="round" trim={line} />
      <Pulse x={dx} y={ZERO_C.y} t={t} r0={10} reach={24} />
      <Reveal x={M} y={170} w={430} size={38} p={prog(t, T.zero, 0.5)}>
        The evidence
      </Reveal>
      <Reveal x={M} y={218} w={430} size={38} p={prog(t, T.zero + 0.1, 0.5)}>
        was somewhere else.
      </Reveal>
    </Page>
  )
}

// ───────────────────────── S3 · the findings board (6–16, 20–22) ─────────────────────────
function Board({ t, x, second }: { t: number; x: number; second: boolean }) {
  const push = 1 + 0.06 * clamp((t - 6) / 10, 0, 1)
  const heads = second ? 1 : prog(t, T.push1 + 0.2, 0.4)
  const chipA = prog(t, T.chipA, 0.3)
  const chipB = prog(t, T.chipB, 0.3)
  const chipC = prog(t, T.chipC, 0.3)
  const days = clamp((t - (T.chipB + 0.35)) / 0.5, 0, 1) * 8
  const pen = prog(t, T.soft - 2, 0.45)
  const copyA = second ? 0 : prog(t, T.copyA, 0.4) * (1 - prog(t, T.chipC - 0.1, 0.3, IN))
  const copyB = second ? 0 : prog(t, T.copyB, 0.4) * (1 - prog(t, T.soft - 0.2, 0.2, IN))
  const sum = second ? prog(t, T.summary, 0.5) : 0
  const pulse = second && t >= T.summary && t < T.summary + 0.5 ? 1 + Math.sin(((t - T.summary) / 0.5) * Math.PI) * 0.06 : 1
  const dim = second ? 1 - 0.5 * prog(t, T.summary, 0.4) : 1
  return (
    <Page x={x}>
      <Stack position="absolute" left={0} top={0} width={960} height={540} scale={push} origin={[0.62, 0.32]}>
        <Text position="absolute" left={224} top={64} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.mute} letterSpacing={1} opacity={heads} noWrap>
          WHAT YOU CHECK
        </Text>
        <Text position="absolute" left={544} top={64} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.mute} letterSpacing={1} opacity={heads} noWrap>
          WHAT SEARCH CONSOLE RECORDED
        </Text>

        <Stack position="absolute" left={0} top={0} width={960} height={540} opacity={dim} scale={pulse}>
          {/* row 1 */}
          <Text position="absolute" left={M} top={86} fontFamily={F.display} fontSize={30} fontWeight="bold" color={C.faint} lineHeight={1} noWrap>
            01
          </Text>
          <Text position="absolute" left={M} top={122} width={150} fontFamily={F.display} fontSize={19} fontWeight="bold" color={C.ink} lineHeight={1.1} noWrap>
            Not indexed
          </Text>
          <Field x={224} y={84} w={300} h={150}>
            <MonoLine y={20} left="GET /sitemap.xml" right="200" rightColor={C.green} />
            <MonoLine y={52} left="GET /" right="200" rightColor={C.green} />
            <Text position="absolute" left={16} top={96} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap>
              answers fine to anyone who asks
            </Text>
          </Field>
          <Field x={544} y={84} w={352} h={150}>
            {chipA > 0 ? <Box position="absolute" left={0} top={0} width={4} height={150} radius={[10, 0, 0, 10]} background={C.red} opacity={chipA} /> : null}
            <Chip x={20} y={18} tone="red" scale={1.5 - 0.5 * chipA} opacity={chipA}>
              Couldn't fetch
            </Chip>
            <Text position="absolute" left={162} top={27} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap opacity={chipA}>
              SITEMAPS
            </Text>
            <Chip x={20} y={64} tone="red" size={12} scale={1.5 - 0.5 * chipB} opacity={chipB}>
              Crawled – currently not indexed
            </Chip>
            <Text position="absolute" left={20} top={104} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap opacity={chipB}>
              PAGES
            </Text>
            {Array.from({ length: 8 }, (_, i) => i).map((i) => (
              <Box key={i} position="absolute" left={70 + i * 15} top={104} width={10} height={10} radius={2} background={days > i ? C.red : "#E8EAED"} />
            ))}
            <Text position="absolute" left={198} top={104} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.red} noWrap opacity={prog(t, T.chipB + 2.5, 0.3)}>
              8 days
            </Text>
          </Field>

          {/* row 2 */}
          <Text position="absolute" left={M} top={248} fontFamily={F.display} fontSize={30} fontWeight="bold" color={C.faint} lineHeight={1} noWrap>
            02
          </Text>
          <Text position="absolute" left={M} top={284} width={150} fontFamily={F.display} fontSize={19} fontWeight="bold" color={C.ink} lineHeight={1.1} noWrap>
            Soft 404
          </Text>
          <Field x={224} y={246} w={300} h={150}>
            <Text position="absolute" left={16} top={20} fontFamily={F.mono} fontSize={12} color={C.ink} noWrap>
              GET /a-page-that-
            </Text>
            <Text position="absolute" left={16} top={44} fontFamily={F.mono} fontSize={12} color={C.ink} noWrap>
              does-not-exist
            </Text>
            <Text position="absolute" right={16} top={20} fontFamily={F.mono} fontSize={12} fontWeight="bold" color={C.green} noWrap>
              200
            </Text>
            <Text position="absolute" left={16} top={98} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap>
              a URL that was never created
            </Text>
          </Field>
          <Field x={544} y={246} w={352} h={150}>
            {chipC > 0 ? <Box position="absolute" left={0} top={0} width={4} height={150} radius={[10, 0, 0, 10]} background={C.red} opacity={chipC} /> : null}
            <Text position="absolute" left={20} top={26} width={312} fontFamily={F.mono} fontSize={12} color={C.ink} noWrap opacity={chipC}>
              same body as the homepage
            </Text>
            <Chip x={20} y={58} tone="red" scale={1.5 - 0.5 * chipC} opacity={chipC}>
              Soft 404
            </Chip>
          </Field>
          {/* the pen circles the request the close-up is about to open */}
          <Path
            position="absolute"
            left={217}
            top={239}
            d="M2 2 H312 V162 H2 Z"
            width={314}
            height={164}
            stroke={C.ink}
            strokeWidth={3.5}
            strokeJoin="round"
            trim={pen}
          />
        </Stack>

        <Note x={M} y={414} w={W} size={22} p={copyA}>
          Google fetched the page. Never indexed it.
        </Note>
        <Note x={M} y={414} w={W} size={22} p={copyB}>
          A wrong URL answered 200 — with the homepage.
        </Note>
        <Reveal x={M} y={404} w={W} size={28} p={sum}>
          Two findings. Neither visible from the outside.
        </Reveal>
      </Stack>
    </Page>
  )
}

// ───────────────────────── S4 · soft 404, close (16–20) ─────────────────────────
// A re-enactment of the 17 Nov record: the page in the window is today's homepage.
function Soft404({ t, props }: { t: number; props: Props }) {
  const host = "aigamepicks.pages.dev"
  const path = typed(t, T.soft, 0.5, "/old-promo-link")
  const ok = prog(t, T.soft + 0.5, 0.3)
  const page = prog(t, T.soft + 0.6, 0.3)
  const stamp = prog(t, T.soft + 0.76, 0.24, IN) // lands on the bar
  const cap1 = prog(t, T.soft + 1.25, 0.4)
  const cap2 = prog(t, T.soft + 1.75, 0.4)
  const arrows = prog(t, T.soft + 2.5, 0.4)
  const same = prog(t, T.soft + 2.75, 0.4)
  const others = ["/blog/typo", "/anything-at-all"]
  return (
    <Page push={slow(t, T.soft, 4)} origin={[0.45, 0.45]}>
      <Text position="absolute" left={M} top={56} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.mute} letterSpacing={1} noWrap>
        {`RE-ENACTED FROM THE 17 NOV 2026 RECORD · HOMEPAGE AS OF ${props.screenshotDate.toUpperCase()}`}
      </Text>

      {/* the browser, loading a page that does not exist */}
      <Box position="absolute" left={M} top={84} width={576} height={304} radius={14} background={C.card} shadow={CARD_SHADOW} overflow="clip">
        <Row position="absolute" left={16} top={16} width={544} height={38} radius={19} background="#F1F3F4" paddingX={16} gap={8} align="center">
          <Box size={10} radius={5} background={C.faint} />
          <Text fontFamily={F.mono} fontSize={14} color={C.mute} noWrap>
            {host}
          </Text>
          <Row align="center">
            <Text fontFamily={F.mono} fontSize={14} fontWeight="bold" color={C.ink} noWrap>
              {path}
            </Text>
            <Box width={8} height={19} background={C.ink} opacity={path.length < 14 ? blink(t) : 0} />
          </Row>
        </Row>
        {ok > 0 ? (
          <Chip x={500} y={23} tone="green" size={12} scale={1.5 - 0.5 * ok} opacity={ok}>
            200
          </Chip>
        ) : null}
        {HOME ? <Image src={HOME} position="absolute" left={0} top={62} width={576} height={242} fit="cover" objectPosition={[0.5, 0]} opacity={page} /> : null}
      </Box>

      {/* two more wrong URLs, same answer */}
      {others.map((u, i) => {
        const p = prog(t, T.soft + 2.0 + i * 0.5, 0.4)
        return (
          <Box
            key={u}
            position="absolute"
            left={664 + 60 * (1 - p)}
            top={112 + i * 54}
            width={232}
            height={42}
            radius={21}
            background={C.card}
            border={`1px solid ${C.line}`}
            shadow={{ y: 3, blur: 10, color: "rgba(32,33,36,0.07)" }}
            opacity={p}
          >
            <Row width="100%" height="100%" paddingX={14} justify="between" align="center">
              <Text fontFamily={F.mono} fontSize={13} color={C.ink} noWrap>
                {u}
              </Text>
              <Text fontFamily={F.mono} fontSize={12} fontWeight="bold" color={C.green} noWrap>
                200
              </Text>
            </Row>
          </Box>
        )
      })}
      {/* each pill ties back to the same browser */}
      {[132, 186].map((top) => (
        <Box key={top} position="absolute" left={646} top={top} width={18 * arrows} height={2} background={C.faint} />
      ))}
      <Text position="absolute" left={664} top={226} width={232} fontFamily={F.mono} fontSize={11} color={C.mute} lineHeight={1.5} opacity={same}>
        {"every one of them:\nthe same homepage"}
      </Text>

      <Stack position="absolute" left={300} top={286} rotate={-7} scale={1.7 - 0.7 * stamp} opacity={stamp}>
        <Box padding={[8, 16]} radius={8} border={`4px solid ${C.red}`} background="rgba(255,255,255,0.94)">
          <Text fontFamily={F.display} fontSize={40} fontWeight="bold" color={C.red} letterSpacing={1} noWrap>
            SOFT 404
          </Text>
        </Box>
      </Stack>
      <Note x={M} y={406} w={W} size={22} p={cap1}>
        A URL that never existed answered 200 — with the homepage.
      </Note>
      <Note x={M} y={442} w={W} size={20} color={C.mute} p={cap2}>
        To Google: a thousand URLs, one page.
      </Note>
    </Page>
  )
}

// ───────────────────────── S5 · fixes, terminal (22–28.47) ─────────────────────────
function Fixes({ t, props, y }: { t: number; props: Props; y: number }) {
  const lines = [
    { at: T.fixes + 0.1, kind: "note", dur: 0.6, text: "# 17 Nov · moved to its own domain" },
    { at: T.out1, kind: "ok", dur: 0, text: "Search Console   homepage   Indexed" },
    { at: T.out2, kind: "ok", dur: 0, text: "Search Console   sitemap    Success" },
    { at: T.cmd2, kind: "cmd", dur: 1.0, text: "$ curl -sI https://aigamepicks.dev/a-page-that-does-not-exist" },
    { at: T.out3, kind: "out", dur: 0, text: "HTTP/2 404" },
    { at: T.note, kind: "note", dur: 0.6, text: "# 27 Nov · verify_bundle → deploy → verify_live" },
  ]
  const flips = [
    { y: 104, label: "01 · SITEMAPS", before: "Couldn't fetch", after: "Success", at: T.out2 },
    { y: 196, label: "01 · PAGES", before: "Crawled – currently not indexed", after: "Indexed", at: T.out1 },
    { y: 288, label: "02 · SOFT 404", before: "Soft 404", after: "404", at: T.out3 },
  ]
  const heads = [
    { from: T.fixes, text: "17 Nov — moved to its own domain" },
    { from: T.fixes + 2, text: "27 Nov — a real 404, checked on every deploy" },
    { from: T.fixes + 4, text: "What Search Console recorded next" },
  ]
  const head = [...heads].reverse().find((h) => t >= h.from) ?? heads[0]
  return (
    <Page dark y={y} push={slow(t, T.fixes, 6, 0.05)} origin={[0.5, 0.45]}>
      <Reveal x={M} y={56} w={W} size={26} p={head.from <= T.fixes ? 1 : prog(t, head.from, 0.4)} color={C.termText}>
        {head.text}
      </Reveal>

      {/* terminal */}
      <Box position="absolute" left={M} top={104} width={520} height={336} radius={12} background={C.termWin} shadow={{ y: 14, blur: 40, color: "rgba(0,0,0,0.45)" }}>
        <Row position="absolute" left={16} top={16} gap={7} align="center">
          <Box size={10} radius={5} background={C.termRed} />
          <Box size={10} radius={5} background="#FBBC04" />
          <Box size={10} radius={5} background={C.termGreen} />
        </Row>
        <Text position="absolute" left={64} top={14} fontFamily={F.mono} fontSize={10} color={C.termMute} noWrap>
          {`verify — ${props.domain} · ${props.screenshotDate}`}
        </Text>
        {lines.map((l, i) => {
          if (t < l.at) return null
          const typing = l.kind === "cmd" || l.kind === "note"
          const text = typing ? typed(t, l.at, l.dur, l.text) : l.text
          const done = text === l.text
          const color = l.kind === "note" ? C.termMute : l.kind === "cmd" ? C.termText : C.termGreen
          return (
            <Row key={l.text} position="absolute" left={18} top={50 + i * 44} align="center" opacity={typing ? 1 : prog(t, l.at, 0.18)}>
              <Text fontFamily={F.mono} fontSize={13} color={color} noWrap>
                {text}
              </Text>
              {typing && !done ? <Box width={8} height={17} background={C.termText} opacity={blink(t)} /> : null}
              {l.kind === "ok" || l.kind === "out" ? (
                <Text fontFamily={F.mono} fontSize={13} fontWeight="bold" color={C.termGreen} noWrap x={10}>
                  ✓
                </Text>
              ) : null}
            </Row>
          )
        })}
      </Box>

      {/* the same findings, flipping red → green */}
      {flips.map((f) => {
        const outP = prog(t, f.at, 0.14, IN)
        const inP = prog(t, f.at + 0.1, 0.3)
        return (
          <Box key={f.label} position="absolute" left={612} top={f.y} width={284} height={76} radius={10} background="rgba(255,255,255,0.06)" border="1px solid rgba(255,255,255,0.12)">
            <Text position="absolute" left={14} top={12} fontFamily={F.mono} fontSize={10} color={C.termMute} letterSpacing={1} noWrap>
              {f.label}
            </Text>
            <Chip x={14} y={34} tone="red" size={12} dark scale={1 - 0.3 * outP} opacity={1 - outP}>
              {f.before}
            </Chip>
            {inP > 0 ? (
              <Chip x={14} y={34} tone="green" size={12} dark scale={0.7 + 0.3 * inP} opacity={inP}>
                {f.after}
              </Chip>
            ) : null}
          </Box>
        )
      })}
      <Text position="absolute" left={612} top={388} width={284} fontFamily={F.mono} fontSize={10} color={C.termMute} lineHeight={1.5} opacity={prog(t, T.note + 0.3, 0.4)}>
        {"21 Nov: a deploy dropped the 404 page.\nSix days, nobody noticed."}
      </Text>
    </Page>
  )
}

// ───────────────────────── S6 · result (28–36.47) ─────────────────────────
// The real Search Console card, with the film's annotation around it.
const CARD = { x: 80, y: 74, w: 800, h: 304.6 }
// The "Total impressions" tile inside the card, measured in the screenshot: 360×219 of its 2134 px.
const K = CARD.w / 2134
const TILE = { x: CARD.x + 360 * K, y: CARD.y + 2 * K, w: 360 * K, h: 219 * K }
const RING = { x: TILE.x - 5, y: TILE.y - 5, w: TILE.w + 10, h: TILE.h + 10 } // drawn on around the tile
// The punch-in: the whole card zooms until this tile fills BIG, where the sharper tile screenshot takes over.
const BIG = { x: M, y: 96, w: 560, h: (TILE.h * 560) / TILE.w }
const INTO = BIG.w / TILE.w
const AIM = { x: BIG.x + BIG.w / 2 - (TILE.x + TILE.w / 2), y: BIG.y + BIG.h / 2 - (TILE.y + TILE.h / 2) }
const SETTLE = 0.04 // the tile arrives this much large and settles, so the cut has a landing
function Result({ t, props, x, punch }: { t: number; props: Props; x: number; punch: { p: number; z: number } }) {
  const ring = prog(t, T.ring, 0.5)
  const claim = `${props.impressions} impressions · ${props.clicks} clicks`
  const drift = slow(t, T.result, 4, 0.04)
  return (
    <Page x={x + AIM.x * punch.p} y={AIM.y * punch.p} push={drift - (drift - 1) * punch.p}>
      <Stack
        position="absolute"
        left={0}
        top={0}
        width={960}
        height={540}
        scale={1 + punch.z}
        origin={[(TILE.x + TILE.w / 2) / 960, (TILE.y + TILE.h / 2) / 540]}
      >
      <Text position="absolute" left={CARD.x} top={52} fontFamily={F.mono} fontSize={10} fontWeight="bold" color={C.mute} letterSpacing={1} noWrap>
        {`SEARCH CONSOLE · ${props.domain} · SCREENSHOT ${props.screenshotDate.toUpperCase()}`}
      </Text>
      <Box position="absolute" left={CARD.x} top={CARD.y} width={CARD.w} height={CARD.h} radius={14} overflow="clip" shadow={CARD_SHADOW} background={C.card}>
        {GSC_CARD ? <Image src={GSC_CARD} width="100%" height="100%" fit="cover" /> : null}
      </Box>
      {/* the pen circles the number, clockwise from its top-left corner */}
      <Path
        position="absolute"
        left={RING.x - 2}
        top={RING.y - 2}
        d={`M2 2 H${RING.w + 2} V${RING.h + 2} H2 Z`}
        width={RING.w + 4}
        height={RING.h + 4}
        stroke={C.ink}
        strokeWidth={3.5}
        strokeJoin="round"
        trim={ring}
      />
      <Reveal x={CARD.x} y={392} w={W} size={30} p={prog(t, T.line1, 0.5)}>
        Three weeks earlier: zero.
      </Reveal>
      <Note x={CARD.x} y={436} w={420} size={22} p={prog(t, T.line2, 0.4)}>
        {claim}
      </Note>
      <Chip x={CARD.x + claim.length * 10.2 + 18} y={434} tone="green" scale={0.7 + 0.3 * prog(t, T.chipD, 0.3)} opacity={prog(t, T.chipD, 0.3)}>
        {props.queriesNote}
      </Chip>
      </Stack>
    </Page>
  )
}

// 4× on the number: the tile screenshot, in the exact place the zoom left it.
function Punch({ t, props }: { t: number; props: Props }) {
  const land = prog(t, T.punch + 0.3, 0.3)
  const ring = 1 - prog(t, T.punch + 0.3, 0.22) // the pen-mark arrived with the zoom; it lifts off
  const stroke = 3.5 * INTO
  return (
    <Page>
      <Stack position="absolute" left={BIG.x} top={BIG.y} width={BIG.w} height={BIG.h} scale={1 + SETTLE - SETTLE * land}>
        <Box position="absolute" left={0} top={0} width={BIG.w} height={BIG.h} radius={8} overflow="clip" shadow={CARD_SHADOW} background="#5837AB">
          {GSC_TILE ? <Image src={GSC_TILE} position="absolute" left={0} top={0} width={BIG.w} height={BIG.h} fit="cover" /> : null}
        </Box>
        {ring > 0 ? (
          <Path
            position="absolute"
            left={-5 * INTO - stroke / 2}
            top={-5 * INTO - stroke / 2}
            d={`M0 0 H${RING.w * INTO} V${RING.h * INTO} H0 Z`}
            width={RING.w * INTO + stroke}
            height={RING.h * INTO + stroke}
            stroke={C.ink}
            strokeWidth={stroke}
            strokeJoin="round"
            opacity={ring}
          />
        ) : null}
      </Stack>
      <Text position="absolute" left={664} top={132} fontFamily={F.display} fontSize={30} fontWeight="bold" color={C.ink} lineHeight={1.1} noWrap>
        impressions
      </Text>
      <Text position="absolute" left={664} top={170} fontFamily={F.display} fontSize={20} color={C.mute} noWrap>
        in 22 days
      </Text>
      <Text position="absolute" left={664} top={226} fontFamily={F.mono} fontSize={14} color={C.ink} noWrap>
        {`${props.clicks} clicks`}
      </Text>
      <Text position="absolute" left={664} top={272} fontFamily={F.mono} fontSize={11} color={C.mute} noWrap>
        {props.windowLabel}
      </Text>
    </Page>
  )
}

// ───────────────────────── S7 · the loop goes on (36–40.47) ─────────────────────────
function Loop({ t, props, x, y }: { t: number; props: Props; x: number; y: number }) {
  const red = prog(t, T.red, 0.3)
  const flip = prog(t, T.flip, 0.16, IN)
  const green = prog(t, T.flip + 0.12, 0.3)
  const sub = prog(t, T.red + 0.3, 0.4)
  const after = prog(t, T.flip + 0.25, 0.4)
  const before = "200 · duplicate"
  const now = "301 → one host"
  return (
    <Page x={x} y={y} push={slow(t, T.loop, 4, 0.04)} origin={[0.45, 0.4]}>
      <Reveal x={M} y={84} w={W} size={30} p={1}>
        Eleven days later, a second copy
      </Reveal>
      <Reveal x={M} y={122} w={W} size={30} p={1}>
        of the site was in Google's index.
      </Reveal>
      <Box position="absolute" left={M} top={210} width={W} height={92} radius={12} background={C.card} shadow={{ y: 6, blur: 18, color: "rgba(32,33,36,0.10)" }}>
        <Text position="absolute" left={22} top={20} fontFamily={F.display} fontSize={20} fontWeight="bold" color={C.faint} noWrap>
          8 DEC
        </Text>
        <Text position="absolute" left={100} top={20} fontFamily={F.mono} fontSize={14} color={C.ink} noWrap>
          {`GET https://www.${props.domain}/`}
        </Text>
        <Text position="absolute" left={100} top={48} fontFamily={F.mono} fontSize={11} color={C.mute} noWrap opacity={sub}>
          www answered 200 — the same site, twice
        </Text>
        <Chip x={W - 18 - chipW(before, 13)} y={30} tone="red" scale={1.5 - 0.5 * red} opacity={red * (1 - flip)}>
          {before}
        </Chip>
        {green > 0 ? (
          <Chip x={W - 18 - chipW(now, 13)} y={30} tone="green" scale={0.7 + 0.3 * green} opacity={green}>
            {now}
          </Chip>
        ) : null}
      </Box>
      <Note x={M} y={342} w={W} size={24} p={after} color={C.green} weight="bold">
        {props.redirectNote}
      </Note>
    </Page>
  )
}

// ───────────────────────── S8 · check your own site (40–48.47) ─────────────────────────
function Checklist({ t, x, y }: { t: number; x: number; y: number }) {
  const rows = [
    { cmd: "Search Console → Pages", expect: "Indexed", hint: "" },
    { cmd: "Search Console → Sitemaps", expect: "Success", hint: "" },
    { cmd: "curl -sI https://yourdomain.com/no-such-page", expect: "404", hint: "" },
    { cmd: "curl -sI https://www.yourdomain.com", expect: "301", hint: "# if your canonical host is the bare domain" },
  ]
  return (
    <Page x={x} y={y} push={slow(t, T.checklist, 8, 0.05)} origin={[0.5, 0.5]}>
      <Reveal x={M} y={80} w={W} size={32} p={1}>
        Four checks for your own site.
      </Reveal>
      {rows.map((r, i) => {
        const at = CHECK[i] // typed from `at`, expected value lands on `at + 1.25`
        const text = typed(t, at, 0.9, r.cmd)
        const done = text === r.cmd
        const chip = prog(t, at + 1.25, 0.3)
        const cw = chipW(r.expect, 13)
        return (
          <Box key={r.cmd} position="absolute" left={M} top={136 + i * 72} width={W} height={60} radius={10} background={C.card} border={`1px solid ${C.line}`} shadow={ROW_SHADOW}>
            <Text position="absolute" left={18} top={17} fontFamily={F.display} fontSize={22} fontWeight="bold" color={C.faint} noWrap>
              {i + 1}
            </Text>
            {/* a row nobody has typed in yet shows what is still to come */}
            <Box position="absolute" left={54} top={26} width={150} height={8} radius={4} background="#E8EAED" opacity={1 - prog(t, at, 0.12)} />
            <Row position="absolute" left={54} top={19} align="center">
              <Text fontFamily={F.mono} fontSize={14} color={C.ink} noWrap>
                {text}
              </Text>
              {t >= at && !done ? <Box width={8} height={18} background={C.ink} opacity={blink(t)} /> : null}
            </Row>
            {r.hint ? (
              <Text position="absolute" left={54 + r.cmd.length * 14 * 0.6 + 12} top={23} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap opacity={prog(t, at + 1.0, 0.3)}>
                {r.hint}
              </Text>
            ) : null}
            <Text position="absolute" right={18 + cw + 12} top={23} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap opacity={chip}>
              expect
            </Text>
            {chip > 0 ? (
              <Chip x={W - 18 - cw} y={16} tone="green" scale={0.7 + 0.3 * chip} opacity={chip}>
                {r.expect}
              </Chip>
            ) : null}
          </Box>
        )
      })}
    </Page>
  )
}

// ───────────────────────── S9 · offer and end card (48–56) ─────────────────────────
function Offer({ t, props, x }: { t: number; props: Props; x: number }) {
  const cta = prog(t, T.end, 0.5)
  return (
    <Page x={x} push={slow(t, T.offer, 8, 0.04)} origin={[0.4, 0.5]}>
      <Reveal x={M} y={104} w={W} size={46} p={1}>
        I run this diagnostic
      </Reveal>
      <Reveal x={M} y={162} w={W} size={46} p={1}>
        for B2B SaaS sites.
      </Reveal>
      {props.pillars.map((p, i) => {
        const e = prog(t, T.pillars + i * 0.5, 0.4)
        return (
          <Row key={p} position="absolute" left={M} top={258 + i * 50} opacity={e} x={-30 * (1 - e)} gap={14} align="center">
            <Box size={22} radius={11} background={C.green} scale={0.6 + 0.4 * e}>
              <Path position="absolute" left={6.5} top={7.5} d="M0 3.6 L3.2 6.8 L9 0.6" width={10} height={9} stroke="#FFFFFF" strokeWidth={2.2} strokeCap="round" strokeJoin="round" />
            </Box>
            <Text fontFamily={F.display} fontSize={24} color={C.ink} noWrap>
              {p}
            </Text>
          </Row>
        )
      })}
      <Box position="absolute" left={M} top={414} height={46} radius={23} background={C.ink} paddingX={20} y={16 * (1 - cta)} opacity={cta}>
        <Row width="100%" height="100%" align="center" gap={12}>
          <Box size={8} radius={4} background="#8AB4F8" />
          <Text fontFamily={F.mono} fontSize={15} fontWeight="bold" color="#FFFFFF" noWrap>
            {props.cta}
          </Text>
        </Row>
      </Box>
      <Text position="absolute" left={M} top={474} fontFamily={F.mono} fontSize={10} color={C.mute} noWrap opacity={cta}>
        technical discovery diagnostic
      </Text>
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
  // No defaultProps here on purpose: in mos 0.1.2 a value passed with --props for a key that
  // also exists in defaultProps is not reliably read back. Merging in code keeps --props dependable.
  render(frame, raw) {
    const props: Props = { ...DEFAULTS, ...(raw as Partial<Props>) }
    const t = frame.exact / FPS
    const dark = t >= T.fixes && t < T.result
    const section =
      t < T.fixes
        ? "01 · EVIDENCE"
        : t < T.result
          ? "02 · FIXES"
          : t < T.checklist
            ? "03 · RESULT"
            : t < T.offer
              ? "04 · CHECK YOURS"
              : "05 · WORK WITH ME"

    const layers: any[] = []
    // S1 → S2: one continuous move through the card's zero
    if (t < T.zero - 0.2) {
      const zoom = t < T.zoom ? 0 : ZOOM * prog(t, T.zoom, DIVE, IN)
      layers.push(<Hook t={t} props={props} zoom={zoom} />)
    }
    if (t >= T.zero - 0.2 && t < T.push1 + PUSH + 0.02) {
      layers.push(<Zero t={t} x={-960 * prog(t, T.push1, PUSH)} />)
    }
    if (t >= T.push1 && t < T.soft) {
      layers.push(<Board t={t} x={960 * (1 - prog(t, T.push1, PUSH))} second={false} />)
    }
    if (t >= T.soft && t < T.boardBack) layers.push(<Soft404 t={t} props={props} />)
    if (t >= T.boardBack && t < T.fixes) layers.push(<Board t={t} x={0} second={true} />)
    if (t >= T.fixes && t < T.result + PUSH + 0.02) {
      layers.push(<Fixes t={t} props={props} y={-540 * prog(t, T.result, PUSH)} />)
    }
    // S6 → the number → S6: zoom into the tile, cut to its close-up, cut back and pull out
    const into = prog(t, T.punch, DIVE, IN)
    const out = 1 - prog(t, T.back, PUSH)
    const punch =
      t < T.punch
        ? { p: 0, z: 0 }
        : t < T.punch + 0.3
          ? { p: into, z: (INTO * (1 + SETTLE) - 1) * into }
          : t < T.back + PUSH
            ? { p: out, z: (INTO - 1) * out }
            : { p: 0, z: 0 }

    if (t >= T.result && t < T.loop + PUSH + 0.02) {
      layers.push(<Result t={t} props={props} x={-960 * prog(t, T.loop, PUSH)} punch={punch} />)
    }
    if (t >= T.punch + 0.3 && t < T.back) layers.push(<Punch t={t} props={props} />)
    if (t >= T.loop && t < T.checklist + PUSH + 0.02) {
      layers.push(<Loop t={t} props={props} x={960 * (1 - prog(t, T.loop, PUSH))} y={-540 * prog(t, T.checklist, PUSH)} />)
    }
    if (t >= T.checklist && t < T.offer + PUSH + 0.02) {
      layers.push(<Checklist t={t} x={-960 * prog(t, T.offer, PUSH)} y={540 * (1 - prog(t, T.checklist, PUSH))} />)
    }
    if (t >= T.offer) layers.push(<Offer t={t} props={props} x={960 * (1 - prog(t, T.offer, PUSH))} />)

    return (
      <Stack width="100%" height="100%" justify="start" align="start" background={dark ? C.term : C.paper}>
        {layers}
        <Box position="absolute" left={0} top={0} width={960} height={540} background={dark ? termLight : paperLight} />
        <Rail t={t} domain={props.domain} section={section} dark={dark} />
        {SOUND ? <Audio src={SOUND} /> : null}
      </Stack>
    )
  },
})
