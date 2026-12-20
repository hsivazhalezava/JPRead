import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist', 'eslint.config.js', 'stylelint.config.js'] },
  tseslint.configs.recommendedTypeChecked,
  reactHooks.configs.flat.recommended,
  { languageOptions: { parserOptions: { projectService: true } } },
  // The TypeScript conventions of CLAUDE.md.
  {
    rules: {
      '@typescript-eslint/consistent-type-assertions': ['error', { assertionStyle: 'never' }],
      '@typescript-eslint/consistent-type-definitions': ['error', 'interface'],
      '@typescript-eslint/no-non-null-assertion': 'error',
      'func-style': ['error', 'expression'],
      'no-restricted-syntax': [
        'error',
        { selector: 'ExportDefaultDeclaration', message: 'Use named exports.' },
        { selector: 'JSXAttribute[name.name="style"]', message: 'Use CSS Modules.' },
      ],
    },
  },
  // Vite reads its config from the default export.
  { files: ['vite.config.ts'], rules: { 'no-restricted-syntax': 'off' } },
);
