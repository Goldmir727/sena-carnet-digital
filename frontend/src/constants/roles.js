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

// El rol interno sigue siendo 'Docente' (BD/permisos); solo cambia la etiqueta visible.
export const displayRole = (r) => (r === 'Docente' ? 'Instructor' : r);

export const ROLE_BADGE_STYLES = {
  Coordinador: 'bg-sena-green text-white',
  Docente: 'bg-blue-600 text-white',
  Aprendiz: 'bg-sena-yellow text-sena-ink',
  Funcionario: 'bg-slate-600 text-white',
  Validador: 'bg-sena-green-dark text-white',
};
