import { useState } from 'react';
import { Camera, CheckCircle2, Droplet, Building2, UserCheck } from 'lucide-react';
import toast from 'react-hot-toast';
import { useUpdateUser } from '../api/users';
import { useUserPhoto } from '../hooks/useUserPhoto';
import { getErr } from '../lib/errors';
import PageHeader from './ui/PageHeader';
import Card from './ui/Card';
import Button from './ui/Button';
import Input from './ui/Input';
import Select from './ui/Select';
import Badge from './ui/Badge';

const TIPOS_SANGRE = ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-'];

function initials(nombres, apellidos, email) {
  const a = (nombres || '')[0] || '';
  const b = (apellidos || '')[0] || (email || '')[0] || '';
  return `${a}${b}`.toUpperCase();
}

/**
 * Onboarding obligatorio del Aprendiz: completa los datos críticos
 * del carnet. La foto solo puede cambiarla un Coordinador. El centro es
 * derivado del grupo y se muestra solo como lectura.
 */
export default function CompleteProfile({ user }) {
  const updateUser = useUpdateUser();

  const [tipoSangre, setTipoSangre] = useState(user?.tipo_sangre || user?.blood_type || '');
  const [errors, setErrors] = useState({});

  const savedPhoto = useUserPhoto(user?.id, user?.foto_perfil);
  const currentPhoto = savedPhoto;
  const faltantes = [
    ...(!user?.tipo_sangre && !tipoSangre ? ['Tipo de sangre'] : []),
  ];
  const saving = updateUser.isPending;

  const onSubmit = async () => {
    const errs = {};
    if (!tipoSangre) errs.tipo_sangre = 'Selecciona tu tipo de sangre';
    if (Object.keys(errs).length) {
      setErrors(errs);
      return;
    }
    setErrors({});
    try {
      if (tipoSangre !== (user?.tipo_sangre || user?.blood_type || '')) {
        await updateUser.mutateAsync({ id: user.id, tipo_sangre: tipoSangre });
      }
      toast.success('Perfil completado. Ya puedes ver tu carnet');
    } catch (e) {
      toast.error(getErr(e));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Bienvenido"
        title="Completa tu perfil"
        description="Completa tu tipo de sangre para consultar tu carnet. La foto la gestiona coordinación."
        icon={UserCheck}
        breadcrumb={[{ label: 'Inicio', to: '/panel' }, { label: 'Completar perfil' }]}
      />

      {faltantes.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-sena-yellow/40 bg-sena-yellow/10 px-4 py-3">
          <span className="text-sm font-medium text-sena-ink">Te falta:</span>
          {faltantes.map((f) => (
            <Badge key={f} variant="yellow">{f}</Badge>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <Card>
          <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sena-tint-100 text-sena-green">
              <Droplet className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-sena-ink">Datos del carnet</h2>
              <p className="text-xs text-slate-400">Esta información aparece impresa en tu carnet</p>
            </div>
          </div>
          <div className="grid gap-4 pt-4 sm:grid-cols-2">
            <Input label="Nombres" value={`${user?.nombres || user?.name || ''}`} disabled />
            <Input label="Apellidos" value={`${user?.apellidos || user?.last_name || ''}`} disabled />
            <Input
              label="Documento"
              value={`${user?.tipo_documento || ''} ${user?.numero_documento || ''}`.trim() || '—'}
              disabled
            />
            <Input label="Correo electrónico" value={user?.email || '—'} disabled />
            <Select
              label="Tipo de sangre"
              options={TIPOS_SANGRE}
              value={tipoSangre}
              onChange={(e) => setTipoSangre(e.target.value)}
              error={errors.tipo_sangre}
              placeholder="Selecciona tu tipo"
              hint="Incluye el RH: por ejemplo O+ u O−"
            />
            <Input
              label="Centro de formación"
              icon={Building2}
              value={user?.centro_nombre || '—'}
              disabled
              hint="Lo asigna coordinación según tu grupo"
            />
          </div>
        </Card>

        <Card className="lg:sticky lg:top-24 lg:self-start">
          <div className="flex flex-col items-center px-2 py-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sena-tint-100 text-sena-green">
              <Camera className="h-5 w-5" />
            </div>
            <h2 className="mt-3 text-base font-semibold text-sena-ink">Foto de perfil</h2>
            <p className="mt-1 text-center text-xs text-slate-400">
              La foto solo puede cambiarla un Coordinador. Si necesitas actualizarla, contacta a coordinación.
            </p>
            {currentPhoto ? (
              <img
                src={currentPhoto}
                alt="Vista previa"
                className="mt-4 h-28 w-28 rounded-full object-cover shadow-soft ring-4 ring-sena-tint-100"
              />
            ) : (
              <div className="mt-4 flex h-28 w-28 items-center justify-center rounded-full bg-sena-green text-3xl font-bold text-white shadow-soft ring-4 ring-sena-tint-100">
                {initials(user?.nombres || user?.name, user?.apellidos || user?.last_name, user?.email)}
              </div>
            )}
            <div className="mt-5 w-full">
              <Button fullWidth icon={CheckCircle2} onClick={onSubmit} loading={saving}>
                Guardar y ver mi carnet
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
