import type { MatchOptions, TradeData } from './types.ts'
import { runAutoMatch } from './autoMatch.ts'
export interface MatchRequest {
  id: string | number
  data: TradeData
  options: MatchOptions
}
export type MatchResponse =
  | { id: MatchRequest['id']; result: ReturnType<typeof runAutoMatch> }
  | { id: MatchRequest['id']; error: string }
self.onmessage = ({
  data: { id, data, options },
}: MessageEvent<MatchRequest>) => {
  let response: MatchResponse
  try {
    response = { id, result: runAutoMatch(data, options) }
  } catch (error) {
    response = { id, error: String(error) }
  }
  self.postMessage(response)
}
