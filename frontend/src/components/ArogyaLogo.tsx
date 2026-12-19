import React from "react";

interface ArogyaLogoProps {
  size?: number;
  className?: string;
}

/**
 * Original ArogyaMitra brand mark:
 * A warm teal-emerald lotus/heart-leaf emblem symbolizing care, health, and Telugu heritage.
 */
export function ArogyaLogo({ size = 40, className = "" }: ArogyaLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="ArogyaMitra Logo"
    >
      <rect width="48" height="48" rx="14" fill="url(#arogyaGrad)" />
      {/* Outer caring petals */}
      <path
        d="M24 11C19.5 16.5 18 22.5 24 29C30 22.5 28.5 16.5 24 11Z"
        fill="white"
        fillOpacity="0.95"
      />
      <path
        d="M14 20C14 26.5 18.2 31.2 24 33C21.2 27.5 18.5 23.2 14 20Z"
        fill="white"
        fillOpacity="0.82"
      />
      <path
        d="M34 20C34 26.5 29.8 31.2 24 33C26.8 27.5 29.5 23.2 34 20Z"
        fill="white"
        fillOpacity="0.82"
      />
      {/* Subtle medical cross accent at base */}
      <path
        d="M24 34V39M21.5 36.5H26.5"
        stroke="white"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <defs>
        <linearGradient
          id="arogyaGrad"
          x1="4"
          y1="4"
          x2="44"
          y2="44"
          gradientUnits="userSpaceOnUse"
        >
          <stop stopColor="#0D9488" />
          <stop offset="1" stopColor="#059669" />
        </linearGradient>
      </defs>
    </svg>
  );
}
