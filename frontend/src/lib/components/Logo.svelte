<script lang="ts">
  // Brand mark: a mishkah (a lamp niche) whose lamp sits on the peak of a bell curve
  // over a histogram. Master file: assets/logo/logo.svg. The previous mark is OldLogo.svelte.
  export let size = 48;

  const uid = Math.random().toString(36).slice(2, 8);
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 128 128"
  fill="none"
  role="img"
  aria-label="Mishkah Stats"
>
  <defs>
    <linearGradient id={`wall-${uid}`} x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2a2e3c"/>
      <stop offset="1" stop-color="#14161e"/>
    </linearGradient>
    <radialGradient id={`glow-${uid}`} cx="64" cy="48" r="58" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#ffc45c" stop-opacity="0.6"/>
      <stop offset="0.45" stop-color="#ffa421" stop-opacity="0.16"/>
      <stop offset="1" stop-color="#ffa421" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id={`curve-${uid}`} x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#4da3ff"/>
      <stop offset="0.5" stop-color="#8a7bff"/>
      <stop offset="1" stop-color="#21c354"/>
    </linearGradient>
    <linearGradient id={`area-${uid}`} x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#7a7bff" stop-opacity="0.45"/>
      <stop offset="1" stop-color="#4da3ff" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id={`flame-${uid}`} cx="0.5" cy="0.62" r="0.6">
      <stop offset="0" stop-color="#fff6dc"/>
      <stop offset="0.55" stop-color="#ffc45c"/>
      <stop offset="1" stop-color="#ff9a1f"/>
    </radialGradient>
    <radialGradient id={`halo-${uid}`} cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#ffb347" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#ffb347" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- the niche -->
  <path d="M15 114 V64 A49 49 0 0 1 113 64 V114 Z" fill={`url(#wall-${uid})`} stroke="#ffc45c" stroke-opacity="0.35" stroke-width="2"/>
  <path d="M15 114 V64 A49 49 0 0 1 113 64 V114 Z" fill={`url(#glow-${uid})`}/>

  <!-- histogram -->
  <g fill="#ffffff" fill-opacity="0.13">
    <rect x="32" y="88" width="10" height="16" rx="4"/>
    <rect x="48" y="79" width="10" height="25" rx="4"/>
    <rect x="64" y="71" width="10" height="33" rx="4"/>
    <rect x="80" y="83" width="10" height="21" rx="4"/>
  </g>

  <!-- the curve -->
  <path d="M26 104 C 44 104, 47 52, 64 52 C 81 52, 84 104, 102 104 Z" fill={`url(#area-${uid})`}/>
  <path d="M26 104 C 44 104, 47 52, 64 52 C 81 52, 84 104, 102 104" stroke={`url(#curve-${uid})`} stroke-width="6" stroke-linecap="round"/>

  <!-- the lamp at the peak -->
  <circle cx="64" cy="42" r="15" fill={`url(#halo-${uid})`}/>
  <path d="M64 29 C 69 36, 71 41, 71 44 A 7 7 0 0 1 57 44 C 57 41, 59 36, 64 29 Z" fill={`url(#flame-${uid})`}/>
  <circle cx="64" cy="52" r="5" fill={`url(#curve-${uid})`}/>
  <circle cx="64" cy="52" r="2" fill="#ffffff"/>

  <!-- the sill -->
  <rect x="7" y="113" width="114" height="9" rx="3" fill="#2f3442" stroke="#ffffff" stroke-opacity="0.12"/>
</svg>
