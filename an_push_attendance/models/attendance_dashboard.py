# -*- coding: utf-8 -*-
from odoo import models, fields, api
from datetime import datetime, timedelta
import pytz


class AttendanceDashboard(models.AbstractModel):
    _name = 'attendance.dashboard'
    _description = 'Attendance Dashboard'

    # Device KPIs
    total_devices = fields.Integer(string='Total Devices', compute='_compute_device_kpis')
    online_devices = fields.Integer(string='Online Devices', compute='_compute_device_kpis')
    offline_devices = fields.Integer(string='Offline Devices', compute='_compute_device_kpis')
    warning_devices = fields.Integer(string='Warning Devices', compute='_compute_device_kpis')

    # Attendance KPIs
    today_attendance_count = fields.Integer(string='Today Attendance', compute='_compute_attendance_kpis')
    week_attendance_count = fields.Integer(string='This Week Attendance', compute='_compute_attendance_kpis')
    month_attendance_count = fields.Integer(string='This Month Attendance', compute='_compute_attendance_kpis')
    pending_process_count = fields.Integer(string='Pending Processing', compute='_compute_attendance_kpis')

    # Command KPIs
    pending_commands = fields.Integer(string='Pending Commands', compute='_compute_command_kpis')
    failed_commands = fields.Integer(string='Failed Commands', compute='_compute_command_kpis')
    successful_commands = fields.Integer(string='Successful Commands', compute='_compute_command_kpis')

    # User KPIs
    total_device_users = fields.Integer(string='Total Device Users', compute='_compute_user_kpis')
    mapped_users = fields.Integer(string='Mapped Users', compute='_compute_user_kpis')
    unmapped_users = fields.Integer(string='Unmapped Users', compute='_compute_user_kpis')
    total_fingerprints = fields.Integer(string='Total Fingerprints', compute='_compute_user_kpis')

    def _compute_device_kpis(self):
        """Compute device-related KPIs"""
        Device = self.env['attendance.device']
        for record in self:
            record.total_devices = Device.search_count([('device_state', '!=', 'inactive')])
            record.online_devices = Device.search_count([('status', '=', 'online'), ('device_state', '=', 'active')])
            record.offline_devices = Device.search_count([('status', '=', 'offline'), ('device_state', '=', 'active')])
            record.warning_devices = Device.search_count([('status', '=', 'warning'), ('device_state', '=', 'active')])

    def _compute_attendance_kpis(self):
        """Compute attendance-related KPIs"""
        AttRecord = self.env['attendance.record']
        today = fields.Date.today()
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)

        for record in self:
            record.today_attendance_count = AttRecord.search_count([
                ('timestamp', '>=', datetime.combine(today, datetime.min.time())),
                ('timestamp', '<', datetime.combine(today + timedelta(days=1), datetime.min.time()))
            ])
            record.week_attendance_count = AttRecord.search_count([
                ('timestamp', '>=', datetime.combine(week_start, datetime.min.time()))
            ])
            record.month_attendance_count = AttRecord.search_count([
                ('timestamp', '>=', datetime.combine(month_start, datetime.min.time()))
            ])
            record.pending_process_count = AttRecord.search_count([
                ('attendance_process_id', '=', False),
                ('mapped_employee_id', '!=', False),
                ('is_duplicate', '=', False)
            ])

    def _compute_command_kpis(self):
        """Compute command-related KPIs"""
        Command = self.env['device.command']
        for record in self:
            record.pending_commands = Command.search_count([('status', '=', 'sent')])
            record.failed_commands = Command.search_count([('status', 'in', ['failed', 'timeout'])])
            record.successful_commands = Command.search_count([('status', '=', 'received')])

    def _compute_user_kpis(self):
        """Compute user-related KPIs"""
        DeviceUser = self.env['device.user']
        Fingerprint = self.env['fingerprint.template']
        for record in self:
            record.total_device_users = DeviceUser.search_count([])
            record.mapped_users = DeviceUser.search_count([('employee_id', '!=', False)])
            record.unmapped_users = DeviceUser.search_count([('employee_id', '=', False)])
            record.total_fingerprints = Fingerprint.search_count([])

    @api.model
    def get_dashboard_data(self):
        """Get all dashboard data for the dashboard view"""
        import logging
        _logger = logging.getLogger(__name__)

        # Default empty response
        empty_response = {
            'device_kpis': {'total': 0, 'online': 0, 'offline': 0, 'warning': 0},
            'attendance_kpis': {'today': 0, 'week': 0, 'month': 0, 'pending': 0},
            'command_kpis': {'pending': 0, 'failed': 0},
            'user_kpis': {'total': 0, 'mapped': 0, 'unmapped': 0, 'fingerprints': 0},
            'attendance_by_day': [],
            'device_status': [],
            'recent_attendance': [],
            'recent_commands': [],
            'devices': [],
        }

        try:
            today = fields.Date.today()
            week_start = today - timedelta(days=today.weekday())
            month_start = today.replace(day=1)

            # Device stats
            Device = self.env['attendance.device']
            total_devices = Device.search_count([('device_state', '!=', 'inactive')])
            online_devices = Device.search_count([('status', '=', 'online'), ('device_state', '=', 'active')])
            offline_devices = Device.search_count([('status', '=', 'offline'), ('device_state', '=', 'active')])
            warning_devices = Device.search_count([('status', '=', 'warning'), ('device_state', '=', 'active')])

            # Attendance stats
            AttRecord = self.env['attendance.record']
            today_attendance = AttRecord.search_count([
                ('timestamp', '>=', datetime.combine(today, datetime.min.time())),
                ('timestamp', '<', datetime.combine(today + timedelta(days=1), datetime.min.time()))
            ])
            week_attendance = AttRecord.search_count([
                ('timestamp', '>=', datetime.combine(week_start, datetime.min.time()))
            ])
            month_attendance = AttRecord.search_count([
                ('timestamp', '>=', datetime.combine(month_start, datetime.min.time()))
            ])
            # Check if is_duplicate and attendance_process_id fields exist (for upgrade compatibility)
            pending_process = 0
            try:
                if 'is_duplicate' in AttRecord._fields and 'attendance_process_id' in AttRecord._fields:
                    pending_process = AttRecord.search_count([
                        ('attendance_process_id', '=', False),
                        ('mapped_employee_id', '!=', False),
                        ('is_duplicate', '=', False)
                    ])
                else:
                    pending_process = AttRecord.search_count([
                        ('mapped_employee_id', '!=', False)
                    ])
            except Exception:
                pending_process = 0

            # Command stats
            Command = self.env['device.command']
            pending_commands = Command.search_count([('status', '=', 'sent')])
            failed_commands = Command.search_count([('status', 'in', ['failed', 'timeout'])])

            # User stats
            DeviceUser = self.env['device.user']
            total_users = DeviceUser.search_count([])
            mapped_users = DeviceUser.search_count([('employee_id', '!=', False)])
            unmapped_users = DeviceUser.search_count([('employee_id', '=', False)])
            total_fingerprints = self.env['fingerprint.template'].search_count([])

            # Get attendance by day for the last 7 days
            attendance_by_day = []
            for i in range(6, -1, -1):
                day = today - timedelta(days=i)
                count = AttRecord.search_count([
                    ('timestamp', '>=', datetime.combine(day, datetime.min.time())),
                    ('timestamp', '<', datetime.combine(day + timedelta(days=1), datetime.min.time()))
                ])
                attendance_by_day.append({
                    'date': day.strftime('%a'),
                    'count': count
                })

            # Get device status distribution
            device_status = [
                {'status': 'Online', 'count': online_devices, 'color': '#28a745'},
                {'status': 'Warning', 'count': warning_devices, 'color': '#ffc107'},
                {'status': 'Offline', 'count': offline_devices, 'color': '#dc3545'},
            ]

            # Recent attendance records
            recent_attendance = AttRecord.search([], limit=10, order='timestamp desc')
            recent_attendance_data = []
            for r in recent_attendance:
                try:
                    employee_name = ''
                    if r.mapped_employee_id:
                        employee_name = r.mapped_employee_id.name or ''
                    if not employee_name and hasattr(r, 'device_user_name'):
                        employee_name = r.device_user_name or ''
                    if not employee_name:
                        employee_name = r.pin or 'Unknown'
                    recent_attendance_data.append({
                        'id': r.id,
                        'employee': employee_name,
                        'timestamp': r.timestamp.strftime('%Y-%m-%d %H:%M:%S') if r.timestamp else '',
                        'device': r.device_id.name if r.device_id else 'Unknown',
                        'status': r.check_status or 'Unknown',
                    })
                except Exception:
                    continue

            # Recent commands
            recent_commands = Command.search([], limit=5, order='create_date desc')
            recent_commands_data = []
            for c in recent_commands:
                try:
                    cmd_text = c.command or ''
                    recent_commands_data.append({
                        'id': c.id,
                        'device': c.device_id.name if c.device_id else 'Unknown',
                        'command': cmd_text[:30] + '...' if len(cmd_text) > 30 else cmd_text,
                        'status': c.status or 'unknown',
                        'date': c.create_date.strftime('%Y-%m-%d %H:%M') if c.create_date else '',
                    })
                except Exception:
                    continue

            # Device list
            devices = Device.search([('device_state', '=', 'active')], limit=10)
            devices_data = []
            for d in devices:
                try:
                    devices_data.append({
                        'id': d.id,
                        'name': d.name or 'Unknown',
                        'serial': d.serial_number or '',
                        'status': d.status or 'unknown',
                        'last_handshake': d.last_handshake.strftime('%Y-%m-%d %H:%M') if d.last_handshake else 'Never',
                        'user_count': d.user_count if hasattr(d, 'user_count') else 0,
                    })
                except Exception:
                    continue

            return {
                'device_kpis': {
                    'total': total_devices,
                    'online': online_devices,
                    'offline': offline_devices,
                    'warning': warning_devices,
                },
                'attendance_kpis': {
                    'today': today_attendance,
                    'week': week_attendance,
                    'month': month_attendance,
                    'pending': pending_process,
                },
                'command_kpis': {
                    'pending': pending_commands,
                    'failed': failed_commands,
                },
                'user_kpis': {
                    'total': total_users,
                    'mapped': mapped_users,
                    'unmapped': unmapped_users,
                    'fingerprints': total_fingerprints,
                },
                'attendance_by_day': attendance_by_day,
                'device_status': device_status,
                'recent_attendance': recent_attendance_data,
                'recent_commands': recent_commands_data,
                'devices': devices_data,
            }
        except Exception as e:
            _logger.error("Error loading dashboard data: %s", str(e))
            return empty_response

    def action_view_devices(self):
        """Open devices view"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Devices',
            'res_model': 'attendance.device',
            'view_mode': 'kanban,list,form',
            'target': 'current',
        }

    def action_view_online_devices(self):
        """Open online devices view"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Online Devices',
            'res_model': 'attendance.device',
            'view_mode': 'kanban,list,form',
            'domain': [('status', '=', 'online')],
            'target': 'current',
        }

    def action_view_offline_devices(self):
        """Open offline devices view"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Offline Devices',
            'res_model': 'attendance.device',
            'view_mode': 'kanban,list,form',
            'domain': [('status', '=', 'offline')],
            'target': 'current',
        }

    def action_view_today_attendance(self):
        """Open today's attendance records"""
        today = fields.Date.today()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Today Attendance',
            'res_model': 'attendance.record',
            'view_mode': 'list,form',
            'domain': [
                ('timestamp', '>=', datetime.combine(today, datetime.min.time())),
                ('timestamp', '<', datetime.combine(today + timedelta(days=1), datetime.min.time()))
            ],
            'target': 'current',
        }

    def action_view_pending_commands(self):
        """Open pending commands view"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Pending Commands',
            'res_model': 'device.command',
            'view_mode': 'list,form',
            'domain': [('status', '=', 'sent')],
            'target': 'current',
        }

    def action_view_failed_commands(self):
        """Open failed commands view"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Failed Commands',
            'res_model': 'device.command',
            'view_mode': 'list,form',
            'domain': [('status', 'in', ['failed', 'timeout'])],
            'target': 'current',
        }

    def action_view_unmapped_users(self):
        """Open unmapped users view"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Unmapped Users',
            'res_model': 'device.user',
            'view_mode': 'list,form',
            'domain': [('employee_id', '=', False)],
            'target': 'current',
        }

    def action_view_pending_processing(self):
        """Open records pending processing"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Pending Processing',
            'res_model': 'attendance.record',
            'view_mode': 'list,form',
            'domain': [
                ('attendance_process_id', '=', False),
                ('mapped_employee_id', '!=', False),
                ('is_duplicate', '=', False)
            ],
            'target': 'current',
        }
