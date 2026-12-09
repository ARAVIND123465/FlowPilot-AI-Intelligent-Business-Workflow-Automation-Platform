/**
 * 3D sculpted faceted metallic/pearl 4-point star cluster matching the hero banner aesthetic.
 * Each star uses 8 beveled triangular facets meeting at its center with subtle lavender lighting.
 */
export function HeroStars() {
  return (
    <div
      className="pointer-events-none select-none absolute right-2 top-1 hidden sm:block"
      aria-hidden="true"
    >
      <svg
        width="176"
        height="156"
        viewBox="0 0 176 156"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          {/* Soft ambient shadow behind sculpted stars */}
          <filter id="star-shadow" x="0" y="0" width="200%" height="200%">
            <feDropShadow
              dx="0"
              dy="8"
              stdDeviation="8"
              floodColor="#7C3AED"
              floodOpacity="0.16"
            />
          </filter>

          {/* Bright pearl-white top highlight */}
          <linearGradient id="facet-bright" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor="#ECEAF5" />
          </linearGradient>

          {/* Soft silver-lavender mid bevel */}
          <linearGradient id="facet-mid" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#E4E2EE" />
            <stop offset="100%" stopColor="#C4C1D4" />
          </linearGradient>

          {/* Cool brushed pewter shadow facet */}
          <linearGradient id="facet-shadow" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#B8B4C9" />
            <stop offset="100%" stopColor="#938FA8" />
          </linearGradient>

          {/* Subtle warm-silver edge highlight */}
          <linearGradient id="facet-rim" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#F8F7FC" />
            <stop offset="100%" stopColor="#D3CFE2" />
          </linearGradient>
        </defs>

        {/* Secondary smaller 3D star (upper right) */}
        <g filter="url(#star-shadow)" transform="translate(110, 6)">
          {/* Center (26, 26), Outer tips (26,0) (52,26) (26,52) (0,26), Inner corners (32,20) (32,32) (20,32) (20,20) */}
          <polygon points="26,26 26,0 20,20" fill="url(#facet-bright)" />
          <polygon points="26,26 26,0 32,20" fill="url(#facet-rim)" />
          <polygon points="26,26 52,26 32,20" fill="url(#facet-mid)" />
          <polygon points="26,26 52,26 32,32" fill="url(#facet-shadow)" />
          <polygon points="26,26 26,52 32,32" fill="url(#facet-shadow)" />
          <polygon points="26,26 26,52 20,32" fill="url(#facet-mid)" />
          <polygon points="26,26 0,26 20,32" fill="url(#facet-mid)" />
          <polygon points="26,26 0,26 20,20" fill="url(#facet-bright)" />
        </g>

        {/* Primary large sculpted 3D star */}
        <g filter="url(#star-shadow)" transform="translate(20, 18)">
          {/* Center (60, 60), Outer tips (60,2) (118,60) (60,118) (2,60), Inner corners (74,46) (74,74) (46,74) (46,46) */}
          {/* Top-left & top-right upper blade */}
          <polygon points="60,60 60,2 46,46" fill="url(#facet-bright)" />
          <polygon points="60,60 60,2 74,46" fill="url(#facet-rim)" />

          {/* Right blade */}
          <polygon points="60,60 118,60 74,46" fill="url(#facet-bright)" />
          <polygon points="60,60 118,60 74,74" fill="url(#facet-shadow)" />

          {/* Bottom blade */}
          <polygon points="60,60 60,118 74,74" fill="url(#facet-shadow)" />
          <polygon points="60,60 60,118 46,74" fill="url(#facet-mid)" />

          {/* Left blade */}
          <polygon points="60,60 2,60 46,74" fill="url(#facet-mid)" />
          <polygon points="60,60 2,60 46,46" fill="url(#facet-bright)" />

          {/* Crisp specular edge lines */}
          <path
            d="M60 2V118M2 60H118"
            stroke="#FFFFFF"
            strokeOpacity="0.65"
            strokeWidth="0.9"
          />
        </g>
      </svg>
    </div>
  )
}
