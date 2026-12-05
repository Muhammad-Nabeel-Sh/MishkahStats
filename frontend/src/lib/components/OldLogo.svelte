<script lang="ts">
  // The previous logo, kept for reference (not used). Glass-neomorphic brand mark: a bell curve over a histogram, in an app-icon tile.
  export let size = 48;

  const uid = Math.random().toString(36).slice(2, 8);
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 64 64"
  fill="none"
  role="img"
  aria-label="Mishkah Stats"
>
  <defs>
    <linearGradient id={`tile-${uid}`} x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#313543" />
      <stop offset="0.55" stop-color="#232633" />
      <stop offset="1" stop-color="#15171f" />
    </linearGradient>
    <linearGradient id={`sheen-${uid}`} x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="rgba(255,255,255,0.16)" />
      <stop offset="1" stop-color="rgba(255,255,255,0)" />
    </linearGradient>
    <linearGradient id={`curve-${uid}`} x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#4da3ff" />
      <stop offset="0.5" stop-color="#8a7bff" />
      <stop offset="1" stop-color="#21c354" />
    </linearGradient>
    <linearGradient id={`area-${uid}`} x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="rgba(122,123,255,0.5)" />
      <stop offset="1" stop-color="rgba(77,163,255,0)" />
    </linearGradient>
  </defs>

  <!-- tile -->
  <rect x="1.25" y="1.25" width="61.5" height="61.5" rx="18"
        fill={`url(#tile-${uid})`} stroke="rgba(255,255,255,0.16)" stroke-width="1.5" />
  <rect x="3.5" y="3.5" width="57" height="26" rx="15"
        fill={`url(#sheen-${uid})`} opacity="0.55" />

  <!-- histogram bars -->
  <g fill="rgba(255,255,255,0.13)">
    <rect x="12" y="42" width="6" height="10" rx="2.6" />
    <rect x="22" y="36" width="6" height="16" rx="2.6" />
    <rect x="32" y="31" width="6" height="21" rx="2.6" />
    <rect x="42" y="39" width="6" height="13" rx="2.6" />
  </g>

  <!-- distribution curve -->
  <path d="M8 52 C 18 52, 20 18, 32 18 C 44 18, 46 52, 56 52 L56 52 L8 52 Z"
        fill={`url(#area-${uid})`} />
  <path d="M8 52 C 18 52, 20 18, 32 18 C 44 18, 46 52, 56 52"
        stroke={`url(#curve-${uid})`} stroke-width="3.4"
        stroke-linecap="round" stroke-linejoin="round" />
  <circle cx="32" cy="18" r="3.6" fill={`url(#curve-${uid})`} />
  <circle cx="32" cy="18" r="1.3" fill="#ffffff" />
</svg>
