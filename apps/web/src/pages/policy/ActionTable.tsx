import type { PolicyDefinition, PolicyEntity } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { DecisionBadge, actionLabel } from "../shared/DecisionBadge";
import { ACTIONS, ENTITIES, LOCKED_ENTITIES, activeAction, changeOf, isAction } from "./model";
import type { Draft } from "./model";

export function actionFieldId(entity: PolicyEntity): string {
  return `policy-action-${entity}`;
}

/** Action per entity. Platform-minimum entities are shown as locked text, not as a control. */
export function ActionTable({
  active,
  draft,
  errors,
  onChange,
}: {
  active: PolicyDefinition;
  draft: Draft;
  errors: Partial<Record<PolicyEntity, string>>;
  onChange: (entity: PolicyEntity, action: Draft["actions"][PolicyEntity]) => void;
}) {
  const c = de.policy.classes;
  return (
    <div className="table-wrap" role="region" tabIndex={0} aria-label={c.title}>
      <table className="policy-actions">
        <caption>{c.title}</caption>
        <thead>
          <tr>
            <th scope="col">{c.column.category}</th>
            <th scope="col">{c.column.activeVersion}</th>
            <th scope="col">{c.column.newVersion}</th>
            <th scope="col">{c.column.change}</th>
          </tr>
        </thead>
        <tbody>
          {ENTITIES.map((entity) => {
            const locked = LOCKED_ENTITIES.has(entity);
            const name = de.entities[entity].label;
            const error = errors[entity];
            const current = activeAction(active, entity);
            const change = changeOf(active, entity, draft.actions[entity]);
            const fieldId = actionFieldId(entity);
            return (
              <tr key={entity}>
                <th scope="row">
                  {name}
                  <span className="field__hint">{de.categories[de.entities[entity].category].label}</span>
                </th>
                <td>
                  {current === null ? (
                    <span className="muted">{c.notSet}</span>
                  ) : (
                    <DecisionBadge decision={current} />
                  )}
                </td>
                <td>
                  {locked ? (
                    <div>
                      <span className="readonly-value">{de.decisions.BLOCK.action}</span>
                      <span className="field__hint">{de.policy.minimum.label}</span>
                    </div>
                  ) : (
                    <>
                      <select
                        id={fieldId}
                        className="select"
                        aria-label={fmt(c.actionSelectLabel, { name })}
                        aria-invalid={error !== undefined}
                        aria-describedby={error !== undefined ? `${fieldId}-error` : undefined}
                        value={draft.actions[entity]}
                        onChange={(event) => {
                          const next = event.target.value;
                          onChange(entity, isAction(next) ? next : "");
                        }}
                      >
                        {draft.actions[entity] === "" && <option value="">{c.choosePlaceholder}</option>}
                        {ACTIONS.map((action) => (
                          <option key={action} value={action}>
                            {actionLabel(action)}
                          </option>
                        ))}
                      </select>
                      {error !== undefined && (
                        <p className="field__error" id={`${fieldId}-error`}>
                          {error}
                        </p>
                      )}
                    </>
                  )}
                </td>
                <td>
                  {locked
                    ? de.policy.change.minimum
                    : change === null
                      ? "–"
                      : de.policy.change[change]}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
