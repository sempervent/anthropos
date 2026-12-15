type ComponentRow = {
  action?: string
  eligible?: boolean
  exclusion_reason?: string | null
  need_improvements?: Record<string, number>
  need_weights?: Record<string, number>
  resource_costs?: Record<string, number>
  energy_costs?: number
  disposition_modifier?: number
  skill_modifier?: number
  stochastic_modifier?: number
  final_utility?: number
  base_score?: number
}

export function DecisionDecomposition({
  components,
  utilities,
  observationTick,
  showRaw,
}: {
  components: Record<string, unknown>[] | undefined
  utilities: { action: string; utility: number }[] | undefined
  observationTick: number | null
  showRaw: boolean
}) {
  if (!components?.length && !utilities?.length) {
    return <p className="muted">Decision telemetry not recorded for this observation tick.</p>
  }

  const rows = (components ?? []) as ComponentRow[]
  const byAction = new Map(utilities?.map((u) => [u.action, u.utility]))

  return (
    <div className="decision-decomp">
      {observationTick !== null && (
        <p className="muted">Recorded at simulation tick {observationTick}.</p>
      )}
      <table className="data-table">
        <thead>
          <tr>
            <th>Action</th>
            <th>Eligible</th>
            <th>Benefits</th>
            <th>Costs</th>
            <th>Traits</th>
            <th>Final</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const benefit = sumWeighted(row.need_improvements, row.need_weights)
            const cost =
              sumObject(row.resource_costs) + (row.energy_costs ?? 0)
            const traits = (row.disposition_modifier ?? 0) + (row.skill_modifier ?? 0)
            const listed = row.action ? byAction.get(row.action) : undefined
            return (
              <tr key={i}>
                <td>{row.action ?? '—'}</td>
                <td>{row.eligible === false ? row.exclusion_reason ?? 'no' : 'yes'}</td>
                <td>{benefit.toFixed(3)}</td>
                <td>{cost.toFixed(3)}</td>
                <td>{traits.toFixed(3)}</td>
                <td title={listed !== undefined ? `listed ${listed}` : ''}>
                  {(row.final_utility ?? listed ?? '—').toString()}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {showRaw && components && (
        <pre className="raw-json">{JSON.stringify(components, null, 2)}</pre>
      )}
    </div>
  )
}

function sumWeighted(needs?: Record<string, number>, weights?: Record<string, number>) {
  if (!needs) return 0
  return Object.entries(needs).reduce(
    (acc, [k, v]) => acc + v * (weights?.[k] ?? 1),
    0,
  )
}

function sumObject(obj?: Record<string, number>) {
  if (!obj) return 0
  return Object.values(obj).reduce((a, b) => a + b, 0)
}