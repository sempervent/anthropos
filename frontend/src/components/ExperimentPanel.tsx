import { useRef } from 'react'
import {
  INTERACTIVE_DEMONSTRATION,
  LEGACY_BASELINE_DEMO,
  NORMALIZED_MULTIGEN_REFERENCE,
  type RunParams,
} from '../api'
import { useObservatory } from '../observatory/ObservatoryContext'

export function ExperimentPanel({ scenarios }: { scenarios: { id: string; name: string }[] }) {
  const {
    params,
    setParams,
    executedConfig,
    loading,
    error,
    runExperiment,
    importExperiment,
    importIssues,
    replayable,
  } = useObservatory()
  const fileRef = useRef<HTMLInputElement>(null)

  const applyDemo = () => setParams({ ...params, ...INTERACTIVE_DEMONSTRATION })
  const applyLegacy = () => setParams({ ...params, ...LEGACY_BASELINE_DEMO })
  const applyReference = () =>
    setParams({
      ...params,
      ...NORMALIZED_MULTIGEN_REFERENCE,
      snapshotInterval: 20,
    })

  const effectiveDetail =
    (executedConfig?.run as { export?: { detail_level?: string } } | undefined)?.export
      ?.detail_level ?? null

  return (
    <aside className="panel controls">
      <h2>Experiment</h2>
      <label>
        Scenario
        <select
          value={params.scenario}
          onChange={(e) => setParams({ ...params, scenario: e.target.value })}
        >
          {scenarios.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Seed
        <input
          type="number"
          value={params.seed}
          onChange={(e) => setParams({ ...params, seed: Number(e.target.value) })}
        />
      </label>
      <label>
        Tick limit
        <input
          type="number"
          value={params.ticks}
          onChange={(e) => setParams({ ...params, ticks: Number(e.target.value) })}
        />
      </label>
      <label>
        Decision ruleset
        <select
          value={params.decisionRuleset}
          onChange={(e) =>
            setParams({
              ...params,
              decisionRuleset: e.target.value as RunParams['decisionRuleset'],
            })
          }
        >
          <option value="societas_legacy">societas_legacy</option>
          <option value="vita_experimental">vita_experimental</option>
          <option value="normalized">normalized</option>
        </select>
      </label>
      <fieldset className="export-detail">
        <legend>Export detail</legend>
        <p className="export-detail-help">
          <strong>Summary</strong> — aggregate metrics only, no individual replay (batch runs).{' '}
          <strong>Standard replay</strong> — interactive observation with physiology, movement,
          reproductive drive, intentions, eligibility, lineage, and core skills.{' '}
          <strong>Full diagnostic</strong> — relationships, knowledge, and extra telemetry (decision
          decomposition only when tracing was enabled for selected individuals before the run).
        </p>
        <label>
          Detail level
          <select
            value={params.exportDetail}
            onChange={(e) =>
              setParams({
                ...params,
                exportDetail: e.target.value as RunParams['exportDetail'],
              })
            }
          >
            <option value="summary">Summary (no replay)</option>
            <option value="standard">Standard replay (default)</option>
            <option value="full">Full diagnostic</option>
          </select>
        </label>
        {effectiveDetail && (
          <p className="muted footnote">Last run executed as: {effectiveDetail}</p>
        )}
      </fieldset>
      <label>
        Decision trace individuals (IDs, max 8)
        <input
          type="text"
          placeholder="e.g. 1, 4, 12"
          value={params.decisionTraceAgents}
          onChange={(e) => setParams({ ...params, decisionTraceAgents: e.target.value })}
        />
      </label>
      <p className="export-detail-help">
        Utility decomposition is recorded only during execution for the listed individuals. Playback
        selection cannot reconstruct untraced decisions.
      </p>
      <label>
        Snapshot interval (0 = auto)
        <input
          type="number"
          min={0}
          value={params.snapshotInterval}
          onChange={(e) => setParams({ ...params, snapshotInterval: Number(e.target.value) })}
        />
      </label>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={params.respectScenarioPreset}
          onChange={(e) => setParams({ ...params, respectScenarioPreset: e.target.checked })}
        />
        Respect scenario preset (world, demography, mechanisms)
      </label>
      {!params.respectScenarioPreset && <AdvancedOverrides params={params} setParams={setParams} />}
      <label className="checkbox">
        <input
          type="checkbox"
          checked={params.sharingEnabled}
          onChange={(e) => setParams({ ...params, sharingEnabled: e.target.checked })}
        />
        Sharing enabled
      </label>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={params.exchangeEnabled}
          onChange={(e) => setParams({ ...params, exchangeEnabled: e.target.checked })}
        />
        Exchange enabled
      </label>
      <p className="panel-note">
        The interactive demonstration uses the normalized ruleset for observable movement and
        reproduction. The scientific baseline preserves historical <code>societas_legacy</code>{' '}
        behavior for comparison.
      </p>
      <button type="button" className="secondary" onClick={applyDemo}>
        Quick demonstration preset
      </button>
      <button type="button" className="secondary" onClick={applyLegacy}>
        Scientific baseline (legacy)
      </button>
      <button type="button" className="secondary" onClick={applyReference}>
        Load normalized multigen reference
      </button>
      <button type="button" className="primary" onClick={() => void runExperiment()} disabled={loading}>
        Run experiment
      </button>
      <button type="button" className="secondary" onClick={() => fileRef.current?.click()}>
        Import experiment JSON
      </button>
      <input
        ref={fileRef}
        type="file"
        accept="application/json"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (!f) return
          void f.text().then((text) => {
            importExperiment(JSON.parse(text), f.size)
          }).catch(() => importExperiment({}, f.size))
        }}
      />
      {!replayable && <p className="warn">Summary-only import — replay disabled.</p>}
      {importIssues.map((issue, i) => (
        <p key={i} className={issue.level === 'error' ? 'error' : 'warn'}>
          {issue.message}
        </p>
      ))}
      {error && <p className="error">{error}</p>}
      {executedConfig && (
        <details className="config-preview">
          <summary>Executed configuration</summary>
          <pre>{JSON.stringify(executedConfig, null, 2)}</pre>
        </details>
      )}
      <button
        type="button"
        className="secondary"
        onClick={() => {
          const blob = new Blob([JSON.stringify({ params, executedConfig }, null, 2)], {
            type: 'application/json',
          })
          const a = document.createElement('a')
          a.href = URL.createObjectURL(blob)
          a.download = 'anthropos-run-config.json'
          a.click()
        }}
      >
        Export run settings
      </button>
    </aside>
  )
}

function AdvancedOverrides({
  params,
  setParams,
}: {
  params: RunParams
  setParams: (p: RunParams) => void
}) {
  return (
    <fieldset className="advanced">
      <legend>Manual world overrides</legend>
      <label>
        World (W×H)
        <MotionPair params={params} setParams={setParams} />
      </label>
      <label>
        Population
        <input
          type="number"
          value={params.initialPopulation}
          onChange={(e) => setParams({ ...params, initialPopulation: Number(e.target.value) })}
        />
      </label>
    </fieldset>
  )
}

function MotionPair({
  params,
  setParams,
}: {
  params: RunParams
  setParams: (p: RunParams) => void
}) {
  return (
    <div className="inline-2">
      <input
        type="number"
        value={params.worldWidth}
        onChange={(e) => setParams({ ...params, worldWidth: Number(e.target.value) })}
      />
      <input
        type="number"
        value={params.worldHeight}
        onChange={(e) => setParams({ ...params, worldHeight: Number(e.target.value) })}
      />
    </div>
  )
}