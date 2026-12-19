const spacing = '/^(margin|padding|inset|top|right|bottom|left)|gap$/';
const lengths = ['px', 'rem', 'em', 'ch', 'ex', 'pt', 'vh', 'vw'];

/** Raw values belong in tokens.css only (D39). */
export default {
  ignoreFiles: ['dist/**', 'src/styles/tokens.css'],
  rules: {
    'color-no-hex': true,
    'color-named': 'never',
    'function-disallowed-list': [
      '/^(rgb|hsl)a?$/',
      '/^(ok)?(lab|lch)$/',
      'hwb',
      'color',
      'light-dark',
    ],
    'declaration-property-value-allowed-list': {
      '/^font(-family|-size)?$/': ['/^var\\(--[\\w-]+\\)$/', 'inherit'],
      '/radius$/': ['/^var\\(--[\\w-]+\\)$/', '0'],
    },
    'declaration-property-unit-disallowed-list': { [spacing]: lengths },
    'no-unknown-custom-properties': true,
  },
  referenceFiles: ['src/styles/tokens.css'],
};
