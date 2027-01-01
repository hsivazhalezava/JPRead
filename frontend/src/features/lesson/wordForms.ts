import type { Token } from '../../api/types';

// By the names of Form in backend/digest/grading/forms.py. Names that explain themselves, such as
// past, are left out.
const EXPLANATIONS: Partial<Record<string, string>> = {
  'te-form': 'connects to what follows, often "and"',
  stem: 'connects to what follows; before a comma, "and"',
  adverbial: 'describes what follows, like "-ly"; before a comma, "and"',
  attributive: 'describes the noun after it',
  passive: 'is done by someone; can also be polite',
  'passive or potential': 'is done, or can do; can also be polite',
  causative: 'makes or lets someone do it',
  potential: 'can do',
};

/** What the forms of a word mean, one line for each form that needs it. */
export const explainForms = ({ forms, is_potential_verb, dictionary_form }: Token): string[] => {
  return forms.flatMap((form) => {
    const meaning = EXPLANATIONS[form];
    if (!meaning) return [];
    const ownWord =
      form === 'potential' && is_potential_verb ? `; ${dictionary_form} is a word of its own` : '';
    return `${forms.length > 1 ? `${form}: ` : ''}${meaning}${ownWord}`;
  });
};
