export const ROLES = {
  COORDINADOR: 'Coordinador',
  DOCENTE: 'Docente',
  APRENDIZ: 'Aprendiz',
  FUNCIONARIO: 'Funcionario',
  VALIDADOR: 'Validador',
};

export const ROLE_ID_NAME = {
  1: 'Coordinador',
  2: 'Docente',
  3: 'Aprendiz',
  4: 'Funcionario',
  5: 'Validador',
};

export function displayRoleName(roleName) {
  if (!roleName) return roleName;
  if (roleName === 'Docente') return 'Instructor';
  return roleName;
}

// Alias para compatibilidad con código existente
export const displayRole = displayRoleName;

export const ROLE_BADGE_STYLES = {
  Coordinador: 'bg-sena-green text-white',
  Docente: 'bg-blue-600 text-white',
  Aprendiz: 'bg-sena-yellow text-sena-ink',
  Funcionario: 'bg-slate-600 text-white',
  Validador: 'bg-sena-green-dark text-white',
};
