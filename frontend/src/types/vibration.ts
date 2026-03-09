export interface TimeFftData {
  time_data: number[]
  fft_frequencies: number[]
  fft_amplitudes: number[]
}

export interface SpectrogramData {
  times: number[]
  frequencies: number[]
  amplitudes: number[][]
}

export interface WaterfallData {
  dates: string[]
  frequencies: number[]
  amplitudes: number[][]
}

export interface KurtogramData {
  levels: number[]
  frequencies: number[]
  kurtosis_map: number[][]
  optimal_freq: number
  optimal_bw: number
}
