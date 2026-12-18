// Placeholders until M4 adds SCP and Tadoku. They show the planned defaults and save nothing.
const ROTATION = [
  ['Monday', 'Wikinews'],
  ['Tuesday', 'SCP Tale'],
  ['Wednesday', 'Wikinews'],
  ['Thursday', 'SCP Tale'],
  ['Friday', 'Wikinews'],
  ['Saturday', 'SCP Tale'],
  ['Sunday', 'Tadoku'],
] as const;
const EXCLUSIONS = ['Sexual content', 'Graphic self-harm'];

export const PlannedSettings = () => {
  return (
    <>
      <fieldset disabled>
        <legend>Weekly rotation (not available yet)</legend>
        <p>Every lesson comes from Wikinews for now.</p>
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
      <fieldset disabled>
        <legend>Leave out of stories (not available yet)</legend>
        {EXCLUSIONS.map((name) => (
          <div key={name}>
            <label>
              <input type="checkbox" defaultChecked /> {name}
            </label>
          </div>
        ))}
      </fieldset>
    </>
  );
};
