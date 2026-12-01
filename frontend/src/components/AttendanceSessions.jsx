import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import api from '../api/client';
import { getErr } from '../lib/errors';
import Card from './ui/Card';
import Button from './ui/Button';
import Modal from './ui/Modal';
import Select from './ui/Select';
import Table from './ui/Table';
import Textarea from './ui/Textarea';
import ErrorState from './ui/ErrorState';

const labels = { presente: 'Presente', tarde: 'Llegada tarde', ausente: 'Inasistencia sin excusa', justificada: 'Inasistencia con excusa' };

export default function AttendanceSessions() {
  const qc = useQueryClient();
  const [id, setId] = useState('');
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(null);
  const [motivo, setMotivo] = useState('');
  const sessions = useQuery({ queryKey: ['attendance-sessions'], queryFn: async () => (await api.get('/sesiones/')).data });
  const records = useQuery({ queryKey: ['attendance-session', id], enabled: !!id, queryFn: async () => (await api.get(`/sesiones/${id}/asistencias`)).data, refetchInterval: 10000 });
  const current = sessions.data?.find((s) => String(s.id) === String(id));
  async function closeSession() {
    if (!window.confirm('¿Cerrar la sesión? Los aprendices sin registro quedarán con inasistencia sin excusa.')) return;
    await mutate(() => api.put(`/sesiones/${id}`, { status: 'realizada' }));
  }
  async function mutate(action) {
    setBusy(true);
    try {
      await action();
      await Promise.all([qc.invalidateQueries({ queryKey: ['attendance-session'] }), qc.invalidateQueries({ queryKey: ['attendance-sessions'] })]);
      setEditing(null);
      toast.success('Registro actualizado');
    } catch (e) { toast.error(getErr(e)); }
    finally { setBusy(false); }
  }
  return <Card>
    <h2 className="mb-3 text-lg font-semibold">Sesiones: asistencia, tardanzas y excusas</h2>
    <p className="mb-3 text-sm text-slate-500">Al cerrar la sesión, los aprendices sin registro quedan con inasistencia sin excusa. Después puedes registrar el motivo de una excusa.</p>
    {sessions.isError ? <ErrorState message={getErr(sessions.error)} onRetry={sessions.refetch} /> : <Select label="Sesión" value={id} placeholder="Selecciona una sesión" onChange={(e) => { setId(e.target.value); setEditing(null); }} options={(sessions.data || []).map((s) => ({ value: s.id, label: `#${s.id} · ${s.ficha_number} · ${s.session_date} · ${s.status}` }))} />}
    {current?.status === 'en_curso' && <Button loading={busy} onClick={closeSession}>Cerrar sesión y registrar inasistencias</Button>}
    {records.isError ? <ErrorState message={getErr(records.error)} onRetry={records.refetch} /> : id && <Table rows={records.data?.registros || []} loading={records.isLoading} keyField="id" columns={[
      { key: 'nombre', label: 'Aprendiz', render: (r) => `${r.name} ${r.last_name}` },
      { key: 'estado', label: 'Estado', render: (r) => labels[r.estado] || r.estado },
      { key: 'excusa', label: 'Motivo' },
      { key: 'acciones', label: '', render: (r) => current?.status === 'realizada' && ['ausente', 'justificada'].includes(r.estado) ? <Button variant="outline" onClick={() => { setEditing(r); setMotivo(r.excusa || ''); }}>{r.estado === 'justificada' ? 'Editar excusa' : 'Registrar excusa'}</Button> : null },
    ]} />}
    <Modal
      open={!!editing}
      onClose={() => !busy && setEditing(null)}
      title={editing?.estado === 'justificada' ? 'Editar excusa' : 'Registrar excusa'}
      description={editing ? `Aprendiz: ${editing.name} ${editing.last_name}` : undefined}
      footer={
        <>
          <Button variant="ghost" disabled={busy} onClick={() => setEditing(null)}>
            Cancelar
          </Button>
          <Button
            loading={busy}
            disabled={motivo.trim().length < 3}
            onClick={() => mutate(() => api.put(`/sesiones/${id}/asistencias/${editing.user_id}/excusa`, { motivo: motivo.trim() }))}
          >
            Guardar excusa
          </Button>
        </>
      }
    >
      <Textarea
        label="Motivo de la inasistencia"
        placeholder="Ej. cita médica, calamidad doméstica…"
        rows={4}
        maxLength={1000}
        value={motivo}
        onChange={(e) => setMotivo(e.target.value)}
        hint="Mínimo 3 caracteres."
        autoFocus
      />
    </Modal>
  </Card>;
}
