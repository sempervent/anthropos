import type { ExperimentResult } from '../types'
import { hydrateExperimentPayload } from '../api'

const MAX_IMPORT_BYTES = 32 * 1024 * 1024

export type ImportIssue = { level: 'error' | 'warning'; message: string }

export type ImportAnalysis = {
  ok: boolean
  issues: ImportIssue[]
  replayable: boolean
  summaryOnly: boolean
  result?: ExperimentResult
}

export function analyzeExperimentImport(raw: unknown, byteLength: number): ImportAnalysis {
  const issues: ImportIssue[] = []
  if (byteLength > MAX_IMPORT_BYTES) {
    return {
      ok: false,
      issues: [{ level: 'error', message: `Import exceeds ${MAX_IMPORT_BYTES} byte limit.` }],
      replayable: false,
      summaryOnly: false,
    }
  }
  if (!raw || typeof raw !== 'object') {
    return {
      ok: false,
      issues: [{ level: 'error', message: 'File is not a JSON object.' }],
      replayable: false,
      summaryOnly: false,
    }
  }
  const root = raw as Record<string, unknown>
  const det = root.deterministic as Record<string, unknown> | undefined
  if (!det) {
    issues.push({ level: 'error', message: 'Missing deterministic experiment payload.' })
    return { ok: false, issues, replayable: false, summaryOnly: false }
  }
  const schema = det.schema_version ?? root.schema_version
  if (schema && typeof schema === 'string' && !schema.startsWith('2.')) {
    issues.push({
      level: 'warning',
      message: `Schema version ${schema} may not match this observatory build.`,
    })
  }

  const snapshots = det.snapshots
  const snapList = Array.isArray(snapshots) ? snapshots : []
  const summaryOnly =
    snapList.length === 0 &&
    !((det.final_state as { agents?: unknown[] } | undefined)?.agents?.length)

  if (summaryOnly) {
    issues.push({
      level: 'warning',
      message: 'Summary-only export: replay snapshots are not available.',
    })
  }

  if (!det.config) {
    issues.push({ level: 'error', message: 'Missing executed configuration.' })
    return { ok: false, issues, replayable: false, summaryOnly }
  }

  try {
    const result = hydrateExperimentPayload(raw as ExperimentResult)
    const hasFatal = issues.some((i) => i.level === 'error')
    return {
      ok: !hasFatal,
      issues,
      replayable: snapList.length > 0,
      summaryOnly,
      result: hasFatal ? undefined : result,
    }
  } catch (e) {
    issues.push({
      level: 'error',
      message: e instanceof Error ? e.message : 'Invalid experiment payload.',
    })
    return { ok: false, issues, replayable: false, summaryOnly }
  }
}