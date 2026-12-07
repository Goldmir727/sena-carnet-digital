import 'package:flutter/material.dart';

import '../models/access_record.dart';
import '../services/access_history_service.dart';

class AccessHistoryScreen extends StatefulWidget {
  const AccessHistoryScreen({super.key, this.embedded = false, this.service});

  final bool embedded;
  final AccessHistoryService? service;

  @override
  State<AccessHistoryScreen> createState() => _AccessHistoryScreenState();
}

class _AccessHistoryScreenState extends State<AccessHistoryScreen> {
  late final AccessHistoryService _service =
      widget.service ?? AccessHistoryService();
  List<AccessRecord> _records = const [];
  bool _loading = true;
  String? _error;
  DateTimeRange? _dateRange;

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  Future<void> _loadHistory() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final records = await _service.getMine(
        desde: _dateRange?.start,
        hasta: _dateRange?.end,
      );
      if (!mounted) return;
      setState(() {
        _records = records;
        _loading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = error.toString().replaceFirst('Exception: ', '');
      });
    }
  }

  Future<void> _selectDateRange() async {
    final range = await showDateRangePicker(
      context: context,
      firstDate: DateTime(2015),
      lastDate: DateTime.now(),
      initialDateRange: _dateRange,
      helpText: 'Filtrar historial por fechas',
      saveText: 'Aplicar',
    );
    if (range == null || !mounted) return;
    setState(() => _dateRange = range);
    await _loadHistory();
  }

  Future<void> _clearDateRange() async {
    setState(() => _dateRange = null);
    await _loadHistory();
  }

  String _dateRangeLabel() {
    final range = _dateRange;
    if (range == null) return '';
    return '${_formatDate(range.start)} – ${_formatDate(range.end)}';
  }

  String _formatDate(DateTime date) =>
      '${date.year.toString().padLeft(4, '0')}-'
      '${date.month.toString().padLeft(2, '0')}-'
      '${date.day.toString().padLeft(2, '0')}';

  void _showRecordDetails(AccessRecord record) {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.transparent,
      isScrollControlled: true,
      builder: (_) => _AccessRecordDetails(record: record),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: widget.embedded
          ? null
          : AppBar(
              title: const Text('Historial de accesos'),
              backgroundColor: const Color(0xFF0A5A39),
              foregroundColor: Colors.white,
              actions: [
                IconButton(
                  tooltip: 'Filtrar por fecha',
                  onPressed: _loading ? null : _selectDateRange,
                  icon: const Icon(Icons.date_range),
                ),
                if (_dateRange != null)
                  IconButton(
                    tooltip: 'Quitar filtro de fechas',
                    onPressed: _loading ? null : _clearDateRange,
                    icon: const Icon(Icons.filter_alt_off),
                  ),
                IconButton(
                  tooltip: 'Actualizar',
                  onPressed: _loading ? null : _loadHistory,
                  icon: const Icon(Icons.refresh),
                ),
              ],
            ),
      backgroundColor: const Color(0xFFF3F6F4),
      body: Column(
        children: [
          if (widget.embedded)
            Padding(
              padding: const EdgeInsets.fromLTRB(18, 16, 14, 4),
              child: Row(
                children: [
                  const Expanded(
                    child: Text(
                      'Historial de accesos',
                      style: TextStyle(
                        color: Color(0xFF17212B),
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Filtrar por fecha',
                    onPressed: _loading ? null : _selectDateRange,
                    icon: const Icon(
                      Icons.date_range,
                      color: Color(0xFF17212B),
                    ),
                  ),
                  if (_dateRange != null)
                    IconButton(
                      tooltip: 'Quitar filtro de fechas',
                      onPressed: _loading ? null : _clearDateRange,
                      icon: const Icon(
                        Icons.filter_alt_off,
                        color: Color(0xFF17212B),
                      ),
                    ),
                  IconButton(
                    tooltip: 'Actualizar',
                    onPressed: _loading ? null : _loadHistory,
                    icon: const Icon(Icons.refresh, color: Color(0xFF17212B)),
                  ),
                ],
              ),
            ),
          if (_dateRange != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(18, 8, 18, 0),
              child: Align(
                alignment: Alignment.centerLeft,
                child: Text(
                  'Fechas: ${_dateRangeLabel()}',
                  style: TextStyle(color: Colors.grey.shade700, fontSize: 13),
                ),
              ),
            ),
          Expanded(child: _buildBody()),
        ],
      ),
    );
  }

  Widget _buildBody() {
    if (_loading) {
      return const Center(
        child: CircularProgressIndicator(color: Color(0xFF0F7A4D)),
      );
    }

    if (_error != null) {
      return _MessageState(
        icon: Icons.cloud_off_outlined,
        message: _error!,
        actionLabel: 'Reintentar',
        onAction: _loadHistory,
      );
    }

    if (_records.isEmpty) {
      return _MessageState(
        icon: Icons.history_toggle_off,
        message: _dateRange == null
            ? 'Aún no tienes registros de acceso.'
            : 'No tienes registros de acceso en estas fechas.',
      );
    }

    return RefreshIndicator(
      color: const Color(0xFF0F7A4D),
      onRefresh: _loadHistory,
      child: ListView.separated(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(18, 20, 18, 28),
        itemCount: _records.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, index) {
          final record = _records[index];
          return _AccessRecordTile(
            record: record,
            onTap: () => _showRecordDetails(record),
          );
        },
      ),
    );
  }
}

class _AccessRecordTile extends StatelessWidget {
  const _AccessRecordTile({required this.record, required this.onTap});

  final AccessRecord record;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final isEntry = record.movement.toLowerCase() == 'entrada';
    final isAttendance = record.movement.toLowerCase() == 'asistencia';
    final accent = isEntry || isAttendance
        ? const Color(0xFF0F7A4D)
        : const Color(0xFF0A5A39);

    return Material(
      color: Colors.white,
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(14),
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: Colors.grey.shade200),
            boxShadow: [
              BoxShadow(
                color: const Color(0xFF17212B).withValues(alpha: 0.04),
                blurRadius: 8,
                offset: const Offset(0, 3),
              ),
            ],
          ),
          child: Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: accent.withValues(alpha: 0.1),
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  isEntry
                      ? Icons.login_rounded
                      : isAttendance
                      ? Icons.fact_check_outlined
                      : Icons.logout_rounded,
                  color: accent,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      record.movement,
                      style: TextStyle(
                        color: accent,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 5),
                    Text(
                      record.center,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        color: Color(0xFF17212B),
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      '${record.day}  ·  ${record.time}',
                      style: TextStyle(
                        color: Colors.grey.shade600,
                        fontSize: 13,
                      ),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, color: Colors.grey),
            ],
          ),
        ),
      ),
    );
  }
}

class _AccessRecordDetails extends StatelessWidget {
  const _AccessRecordDetails({required this.record});

  final AccessRecord record;

  String _formatDate(String value) {
    final date = DateTime.tryParse(value);
    if (date == null) return value.isEmpty ? 'No disponible' : value;
    return '${date.day.toString().padLeft(2, '0')}/'
        '${date.month.toString().padLeft(2, '0')}/${date.year}';
  }

  String _formatTime() {
    final timestamp = record.timestamp?.toLocal();
    if (timestamp == null) {
      return record.time.isEmpty ? 'No disponible' : record.time;
    }
    return '${timestamp.hour.toString().padLeft(2, '0')}:'
        '${timestamp.minute.toString().padLeft(2, '0')}:'
        '${timestamp.second.toString().padLeft(2, '0')}';
  }

  @override
  Widget build(BuildContext context) {
    final isEntry = record.movement.toLowerCase() == 'entrada';
    final isAttendance = record.movement.toLowerCase() == 'asistencia';
    final accent = isEntry || isAttendance
        ? const Color(0xFF0F7A4D)
        : const Color(0xFF0A5A39);

    return Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: SingleChildScrollView(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(24, 12, 24, 24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 38,
                    height: 4,
                    decoration: BoxDecoration(
                      color: Colors.grey.shade300,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                const SizedBox(height: 20),
                Row(
                  children: [
                    Container(
                      width: 46,
                      height: 46,
                      decoration: BoxDecoration(
                        color: accent.withValues(alpha: 0.1),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        isEntry
                            ? Icons.login_rounded
                            : isAttendance
                            ? Icons.fact_check_outlined
                            : Icons.logout_rounded,
                        color: accent,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Detalle del acceso',
                            style: TextStyle(
                              color: Color(0xFF17212B),
                              fontSize: 18,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                          Text(
                            record.movement,
                            style: TextStyle(
                              color: accent,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                    IconButton(
                      tooltip: 'Cerrar',
                      onPressed: () => Navigator.pop(context),
                      icon: const Icon(Icons.close),
                    ),
                  ],
                ),
                const Divider(height: 28),
                _AccessDetailRow(
                  icon: Icons.location_on_outlined,
                  label: 'Centro o ubicación',
                  value: record.center,
                ),
                _AccessDetailRow(
                  icon: Icons.calendar_today_outlined,
                  label: 'Fecha',
                  value: _formatDate(record.day),
                ),
                _AccessDetailRow(
                  icon: Icons.schedule_outlined,
                  label: 'Hora',
                  value: _formatTime(),
                ),
                _AccessDetailRow(
                  icon: Icons.tag,
                  label: 'Registro',
                  value: '#${record.id}',
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _AccessDetailRow extends StatelessWidget {
  const _AccessDetailRow({
    required this.icon,
    required this.label,
    required this.value,
  });

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 19, color: const Color(0xFF0F7A4D)),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                ),
                const SizedBox(height: 3),
                Text(
                  value,
                  style: const TextStyle(
                    color: Color(0xFF17212B),
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _MessageState extends StatelessWidget {
  const _MessageState({
    required this.icon,
    required this.message,
    this.actionLabel,
    this.onAction,
  });

  final IconData icon;
  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 52, color: const Color(0xFF17212B)),
            const SizedBox(height: 14),
            Text(message, textAlign: TextAlign.center),
            if (actionLabel != null) ...[
              const SizedBox(height: 16),
              OutlinedButton.icon(
                onPressed: onAction,
                icon: const Icon(Icons.refresh),
                label: Text(actionLabel!),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
