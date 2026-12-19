// Placeholder: the rotation is not in a milestone yet. It shows a default and saves nothing.
const ROTATION = [
  ['Monday', 'Wikinews'],
  ['Tuesday', 'SCP Foundation Japan'],
  ['Wednesday', 'Wikinews'],
  ['Thursday', 'SCP Foundation Japan'],
  ['Friday', 'Wikinews'],
  ['Saturday', 'SCP Foundation Japan'],
  ['Sunday', 'Tadoku'],
] as const;

export const PlannedSettings = () => {
  return (
    <fieldset disabled>
      <legend>Weekly rotation (not available yet)</legend>
      <p>For now, choose the source of each lesson on the Today screen.</p>
      {ROTATION.map(([day, source]) => (
        <div key={day}>
          <label>
            {day}{' '}
            <select defaultValue={source}>
              <option>{source}</option>
            </select>
          </label>
        </div>
      ))}
    </fieldset>
  );
};
