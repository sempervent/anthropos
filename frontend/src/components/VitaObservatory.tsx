import { useMemo } from 'react'
import { SeriesChart } from './SeriesChart'
import { useObservatory } from '../observatory/ObservatoryContext'

export function VitaObservatory() {
  const { result, playbackTick } = useObservatory()
  const metrics = result?.deterministic.metrics.points ?? []
  const ticks = metrics.map((m) => m.tick)
  const visible = metrics.filter((m) => m.tick <= playbackTick)

  const demographics = useMemo(() => {
    const m = result?.deterministic.metrics as { demographics?: Record<string, unknown> } | undefined
    return m?.demographics
  }, [result])

  const pipe = useMemo(() => {
    const m = result?.deterministic.metrics as {
      reproduction_pipeline?: { by_generation?: Record<string, Record<string, number>> }
    }
    return m?.reproduction_pipeline
  }, [result])

  return (
    <div className="vita-panel">
      <h2>VITA — Demographic observatory</h2>
      {metrics.length === 0 && <p className="muted">Run or import an experiment with metrics.</p>}
      <SeriesChart
        title="Living population"
        ticks={ticks}
        highlightTick={playbackTick}
        series={[{ label: 'population', color: '#6fcf97', values: metrics.map((m) => m.population) }]}
      />
      <SeriesChart
        title="Births and deaths (cumulative)"
        ticks={ticks}
        highlightTick={playbackTick}
        series={[
          { label: 'births', color: '#82d9ff', values: metrics.map((m) => m.births_cumulative) },
          { label: 'deaths', color: '#e07070', values: metrics.map((m) => m.deaths_cumulative) },
        ]}
      />
      <p className="muted chart-foot">
        Through tick {playbackTick}: population {visible.at(-1)?.population ?? '—'}
      </p>
      {demographics && (
        <dl className="demographic-strip">
          <dt>Reproduction successes (run)</dt>
          <dd>{String(demographics.reproduction_successes ?? '—')}</dd>
          <dt>Juvenile deaths (run)</dt>
          <dd>{String(demographics.juvenile_deaths ?? '—')}</dd>
          <dt>Max generation (run)</dt>
          <dd>{String(demographics.max_generation_observed ?? '—')}</dd>
          <dt>Population cap events</dt>
          <dd>{String(demographics.population_cap_events ?? '—')}</dd>
        </dl>
      )}
      {pipe?.by_generation && <FunnelByGeneration data={pipe.by_generation} />}
    </div>
  )
}

function FunnelByGeneration({ data }: { data: Record<string, Record<string, number>> }) {
  const gens = Object.keys(data).sort((a, b) => Number(a) - Number(b))
  return (
    <div className="funnel-panel">
      <h3>Reproduction funnel by generation</h3>
      <p className="muted footnote">
        Counts mix agent-ticks and event totals from pipeline instrumentation — not a single
        conversion denominator.
      </p>
      <table className="data-table">
        <thead>
          <tr>
            <th>Gen</th>
            <th>Births</th>
            <th>Mutual eligible (agent-ticks)</th>
            <th>Candidates</th>
            <th>Won</th>
            <th>Succeeded</th>
            <th>Deaths</th>
          </tr>
        </thead>
        <tbody>
          {gens.map((g) => {
            const row = data[g]
            return (
              <tr key={g}>
                <td>{g}</td>
                <td>{row.births ?? '—'}</td>
                <td>{row.partner_mutually_eligible ?? '—'}</td>
                <td>{row.candidate_generated ?? '—'}</td>
                <td>{row.candidate_won ?? '—'}</td>
                <td>{row.succeeded ?? '—'}</td>
                <td>{row.deaths ?? '—'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}