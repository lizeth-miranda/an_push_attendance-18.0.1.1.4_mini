from odoo import models, fields, api
from datetime import datetime, time, timedelta
from dateutil.relativedelta import relativedelta
import xlsxwriter
from io import BytesIO
import base64
from odoo.exceptions import ValidationError
from pytz import timezone
import logging

_logger = logging.getLogger(__name__)


class AttendanceRecordReportWizard(models.TransientModel):
    _name = 'attendance.record.report.wizard'
    _description = 'Attendance Record Report Wizard'

    employee_ids = fields.Many2many('hr.employee', string='Employees')
    department_id = fields.Many2one('hr.department', string='Department')
    device_ids = fields.Many2many('attendance.device', string='Devices')
    pin_ids = fields.Many2many('device.user', string='Device Users', help="Device users for filtering attendance records")
    filter_by = fields.Selection([
        ('all', 'All'),
        ('department', 'Department'),
        ('employee', 'Employee'),
        ('device', 'Device'),
        ('pin', 'Device Users'),
    ], string='Filter By', default='all')
    date_filter = fields.Selection([
        ('today', 'Today'),
        ('yesterday', 'Yesterday'),
        ('this_week', 'This Week'),
        ('last_week', 'Last Week'),
        ('this_month', 'This Month'),
        ('last_month', 'Last Month'),
        ('this_year', 'This Year'),
        ('custom', 'Custom'),
    ], string='Date Filter', default='today')
    start_date = fields.Date(string='Start Date', default=fields.Date.today)
    end_date = fields.Date(string='End Date', default=fields.Date.today)
    excel_file = fields.Binary('Excel Report')
    file_name = fields.Char('File Name')
    combine_sheets = fields.Boolean(string='Combine Sheets', default=False)
    show_all_days = fields.Boolean(string='Show All Days', default=False)

    @api.onchange('filter_by')
    def _onchange_filter_by(self):
        if self.filter_by == 'all':
            self.employee_ids = self.env['hr.employee'].search([])
            self.department_id = False
            self.device_ids = False
            self.pin_ids = False
        elif self.filter_by == 'department':
            self.employee_ids = False
            self.device_ids = False
            self.pin_ids = False
        elif self.filter_by == 'device':
            self.employee_ids = False
            self.department_id = False
            self.pin_ids = False
        elif self.filter_by == 'pin':
            self.employee_ids = False
            self.department_id = False
            self.device_ids = False
        else:  # employee
            self.department_id = False
            self.device_ids = False
            self.pin_ids = False

    @api.onchange('date_filter')
    def _onchange_date_filter(self):
        today = fields.Date.today()

        dates = {
            'today': (today, today),
            'this_week': (today - timedelta(days=today.weekday()),
                          today + timedelta(days=6 - today.weekday())),
            'last_week': (today - timedelta(days=today.weekday() + 7),
                          today - timedelta(days=today.weekday() + 1)),
            'this_month': (today.replace(day=1),
                           (today.replace(day=1) + relativedelta(months=1, days=-1))),
            'last_month': ((today.replace(day=1) - relativedelta(months=1)),
                           (today.replace(day=1) - relativedelta(days=1)))
        }

        if self.date_filter in dates:
            self.start_date, self.end_date = dates[self.date_filter]

    @api.onchange('department_id')
    def _onchange_department(self):
        if self.department_id:
            self.employee_ids = self.env['hr.employee'].search([
                ('department_id', '=', self.department_id.id)
            ])

    def export_excel(self):
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1
        })
        cell_format = workbook.add_format({
            'align': 'center', 'valign': 'vcenter', 'border': 1
        })
        red_format = workbook.add_format({
            'align': 'center', 'valign': 'vcenter', 'border': 1, 'color': 'red'
        })

        # Build domain for attendance records
        domain = [
            ('timestamp', '>=', datetime.combine(self.start_date, time.min)),
            ('timestamp', '<=', datetime.combine(self.end_date, time.max))
        ]

        if self.filter_by == 'device' and self.device_ids:
            domain.append(('device_id', 'in', self.device_ids.ids))

        if self.filter_by == 'pin' and self.pin_ids:
            pins = self.pin_ids.mapped('pin')
            if pins:
                domain.append(('pin', 'in', pins))

        if self.combine_sheets:
            worksheet = workbook.add_worksheet('Combined Attendance')
            headers = ["Employee/PIN", "Date", "Day", "Time", "Device", "Status", "Shift Period"]

            for col, header in enumerate(headers):
                worksheet.write(0, col, header, header_format)
                worksheet.set_column(col, col, 15)

            row = 1

            if self.filter_by in ['all', 'department', 'employee']:
                employees = self.employee_ids
                for employee in employees:
                    emp_domain = domain + [('mapped_employee_id', '=', employee.id)]
                    self._write_employee_records(worksheet, employee, emp_domain, cell_format, red_format, row)
                    row += 1
            elif self.filter_by == 'device':
                for device in self.device_ids:
                    # Get all unique PINs for this device
                    device_domain = domain + [('device_id', '=', device.id)]
                    records = self.env['attendance.record'].search(device_domain, order='timestamp asc')

                    # Group records by PIN
                    pin_groups = {}
                    for record in records:
                        if record.pin not in pin_groups:
                            pin_groups[record.pin] = []
                        pin_groups[record.pin].append(record)

                    # Create a sheet for each PIN
                    for pin, pin_records in pin_groups.items():
                        # Get device user info if available
                        device_user = self.env['device.user'].search([
                            ('pin', '=', pin),
                            ('device_id', '=', device.id)
                        ], limit=1)

                        user_name = device_user.name if device_user else ""
                        sheet_name = f"{device.name[:15]}-PIN:{pin}"
                        if user_name:
                            sheet_name = f"{device.name[:10]}-{pin}-{user_name}"

                        worksheet = workbook.add_worksheet(sheet_name[:31])
                        headers = ["Date", "Day", "Time", "Status", "Shift Period"]

                        for col, header in enumerate(headers):
                            worksheet.write(0, col, header, header_format)
                            worksheet.set_column(col, col, 15)

                        # Add header with PIN and user info
                        row = 1
                        worksheet.merge_range(row, 0, row, 4, f"Device: {device.name}", cell_format)
                        row += 1
                        worksheet.merge_range(row, 0, row, 4, f"PIN: {pin}", cell_format)
                        row += 1

                        if device_user:
                            if device_user.name:
                                worksheet.merge_range(row, 0, row, 4, f"User Name: {device_user.name}", cell_format)
                                row += 1
                            if device_user.employee_id:
                                worksheet.merge_range(row, 0, row, 4, f"Employee: {device_user.employee_id.name}", cell_format)
                                row += 1

                        row += 1  # Add empty row for spacing

                        # Write the records for this PIN
                        self._write_device_pin_sheet(worksheet, pin_records, cell_format, red_format, row)
            elif self.filter_by == 'pin':
                # Create a separate sheet for each PIN
                for device_user in self.pin_ids:
                    pin = device_user.pin
                    name = device_user.name or ''
                    employee_name = device_user.employee_id.name if device_user.employee_id else ''

                    # Use name if available, otherwise just the PIN
                    sheet_name = f"PIN-{pin}"
                    if name:
                        sheet_name = f"{pin}-{name}"

                    worksheet = workbook.add_worksheet(sheet_name[:31])
                    headers = ["Date", "Day", "Time", "Device", "Status", "Shift Period"]

                    for col, header in enumerate(headers):
                        worksheet.write(0, col, header, header_format)
                        worksheet.set_column(col, col, 15)

                    # Add header with PIN and user info
                    row = 1
                    worksheet.merge_range(row, 0, row, 5, f"PIN: {pin}", cell_format)
                    row += 1

                    if name:
                        worksheet.merge_range(row, 0, row, 5, f"User Name: {name}", cell_format)
                        row += 1

                    if employee_name:
                        worksheet.merge_range(row, 0, row, 5, f"Employee: {employee_name}", cell_format)
                        row += 1

                    row += 1  # Add empty row for spacing

                    # Get records for this PIN
                    pin_domain = domain + [('pin', '=', pin)]
                    records = self.env['attendance.record'].search(pin_domain, order='timestamp asc')
                    self._write_pin_sheet(worksheet, records, cell_format, red_format)
        else:
            if self.filter_by in ['all', 'department', 'employee']:
                for employee in self.employee_ids:
                    worksheet = workbook.add_worksheet(employee.name[:31])
                    headers = ["Date", "Day", "Time", "Device", "Status", "Shift Period"]

                    for col, header in enumerate(headers):
                        worksheet.write(0, col, header, header_format)
                        worksheet.set_column(col, col, 15)

                    emp_domain = domain + [('mapped_employee_id', '=', employee.id)]
                    self._write_employee_separate_sheet(worksheet, employee, emp_domain, cell_format, red_format)
            elif self.filter_by == 'device':
                for device in self.device_ids:
                    # Get all unique PINs for this device
                    device_domain = domain + [('device_id', '=', device.id)]
                    records = self.env['attendance.record'].search(device_domain, order='timestamp asc')

                    # Group records by PIN
                    pin_groups = {}
                    for record in records:
                        if record.pin not in pin_groups:
                            pin_groups[record.pin] = []
                        pin_groups[record.pin].append(record)

                    # Create a sheet for each PIN
                    for pin, pin_records in pin_groups.items():
                        # Get device user info if available
                        device_user = self.env['device.user'].search([
                            ('pin', '=', pin),
                            ('device_id', '=', device.id)
                        ], limit=1)

                        user_name = device_user.name if device_user else ""
                        sheet_name = f"{device.name[:15]}-PIN:{pin}"
                        if user_name:
                            sheet_name = f"{device.name[:10]}-{pin}-{user_name}"

                        worksheet = workbook.add_worksheet(sheet_name[:31])
                        headers = ["Date", "Day", "Time", "Status", "Shift Period"]

                        for col, header in enumerate(headers):
                            worksheet.write(0, col, header, header_format)
                            worksheet.set_column(col, col, 15)

                        # Add header with PIN and user info
                        row = 1
                        worksheet.merge_range(row, 0, row, 4, f"Device: {device.name}", cell_format)
                        row += 1
                        worksheet.merge_range(row, 0, row, 4, f"PIN: {pin}", cell_format)
                        row += 1

                        if device_user:
                            if device_user.name:
                                worksheet.merge_range(row, 0, row, 4, f"User Name: {device_user.name}", cell_format)
                                row += 1
                            if device_user.employee_id:
                                worksheet.merge_range(row, 0, row, 4, f"Employee: {device_user.employee_id.name}", cell_format)
                                row += 1

                        row += 1  # Add empty row for spacing

                        # Write the records for this PIN
                        self._write_device_pin_sheet(worksheet, pin_records, cell_format, red_format, row)
        workbook.close()
        output.seek(0)
        excel_data = base64.b64encode(output.read())
        filename = f'Attendance_Record_Report_{self.start_date}_{self.end_date}.xlsx'
        self.write({'excel_file': excel_data, 'file_name': filename})

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/?model={self._name}&id={self.id}&field=excel_file&filename={filename}&download=true',
            'target': 'self',
        }

    def _write_records_to_sheet(self, worksheet, records, cell_format, start_row):
        row = start_row
        for record in records:
            timestamp = fields.Datetime.context_timestamp(self, record.timestamp)
            current_date = timestamp.date()
            hour = timestamp.hour
            shift_period = "Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 17 else "Evening"

            # Determine display name (employee name or PIN)
            device_user = self.env['device.user'].search([
                ('pin', '=', record.pin),
                ('device_id', '=', record.device_id.id)
            ], limit=1)

            # Show PIN with name if available
            if device_user and device_user.name:
                display_name = f"PIN: {record.pin} - {device_user.name}"
            elif record.mapped_employee_id:
                display_name = f"PIN: {record.pin} - {record.mapped_employee_id.name}"
            else:
                display_name = f"PIN: {record.pin}"

            # Determine status
            prev_record = self.env['attendance.record'].search([
                ('pin', '=', record.pin),
                ('device_id', '=', record.device_id.id),
                ('timestamp', '<', record.timestamp),
                ('timestamp', '>=', datetime.combine(current_date, time.min))
            ], order='timestamp desc', limit=1)

            status = "Check In" if not prev_record else "Check Out"

            worksheet.write(row, 0, display_name, cell_format)
            worksheet.write(row, 1, current_date.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 2, current_date.strftime('%A'), cell_format)
            worksheet.write(row, 3, timestamp.strftime('%H:%M'), cell_format)
            worksheet.write(row, 4, record.device_id.name, cell_format)
            worksheet.write(row, 5, status, cell_format)
            worksheet.write(row, 6, shift_period, cell_format)
            row += 1

        return row

    def _write_employee_records(self, worksheet, employee, domain, cell_format, red_format, start_row):
        row = start_row
        current_date = self.start_date
        while current_date <= self.end_date:
            date_domain = domain + [
                ('timestamp', '>=', datetime.combine(current_date, time.min)),
                ('timestamp', '<=', datetime.combine(current_date, time.max))
            ]
            records = self.env['attendance.record'].search(date_domain, order='timestamp asc')

            if records:
                for record in records:
                    timestamp = fields.Datetime.context_timestamp(self, record.timestamp)
                    hour = timestamp.hour
                    shift_period = "Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 17 else "Evening"

                    prev_record = self.env['attendance.record'].search([
                        ('mapped_employee_id', '=', employee.id),
                        ('timestamp', '<', record.timestamp),
                        ('timestamp', '>=', datetime.combine(current_date, time.min))
                    ], order='timestamp desc', limit=1)

                    status = "Check In" if not prev_record else "Check Out"

                    worksheet.write(row, 0, employee.name, cell_format)
                    worksheet.write(row, 1, current_date.strftime('%Y-%m-%d'), cell_format)
                    worksheet.write(row, 2, current_date.strftime('%A'), cell_format)
                    worksheet.write(row, 3, timestamp.strftime('%H:%M'), cell_format)
                    worksheet.write(row, 4, record.device_id.name, cell_format)
                    worksheet.write(row, 5, status, cell_format)
                    worksheet.write(row, 6, shift_period, cell_format)
                    row += 1
            elif self.show_all_days:
                worksheet.write(row, 0, employee.name, cell_format)
                worksheet.write(row, 1, current_date.strftime('%Y-%m-%d'), cell_format)
                worksheet.write(row, 2, current_date.strftime('%A'), cell_format)
                for col in range(3, 7):
                    worksheet.write(row, col, '-', red_format)
                row += 1

            current_date += timedelta(days=1)

        return row

    def _write_employee_separate_sheet(self, worksheet, employee, domain, cell_format, red_format):
        row = 1
        current_date = self.start_date
        while current_date <= self.end_date:
            date_domain = domain + [
                ('timestamp', '>=', datetime.combine(current_date, time.min)),
                ('timestamp', '<=', datetime.combine(current_date, time.max))
            ]
            records = self.env['attendance.record'].search(date_domain, order='timestamp asc')

            if records:
                first_row = True
                for record in records:
                    if first_row:
                        worksheet.write(row, 0, current_date.strftime('%Y-%m-%d'), cell_format)
                        worksheet.write(row, 1, current_date.strftime('%A'), cell_format)
                        first_row = False
                    else:
                        worksheet.write(row, 0, '', cell_format)
                        worksheet.write(row, 1, '', cell_format)

                    timestamp = fields.Datetime.context_timestamp(self, record.timestamp)
                    hour = timestamp.hour
                    shift_period = "Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 17 else "Evening"

                    prev_record = self.env['attendance.record'].search([
                        ('mapped_employee_id', '=', employee.id),
                        ('timestamp', '<', record.timestamp),
                        ('timestamp', '>=', datetime.combine(current_date, time.min))
                    ], order='timestamp desc', limit=1)

                    status = "Check In" if not prev_record else "Check Out"

                    worksheet.write(row, 2, timestamp.strftime('%H:%M'), cell_format)
                    worksheet.write(row, 3, record.device_id.name, cell_format)
                    worksheet.write(row, 4, status, cell_format)
                    worksheet.write(row, 5, shift_period, cell_format)
                    row += 1
            elif self.show_all_days:
                worksheet.write(row, 0, current_date.strftime('%Y-%m-%d'), cell_format)
                worksheet.write(row, 1, current_date.strftime('%A'), cell_format)
                for col in range(2, 6):
                    worksheet.write(row, col, '-', red_format)
                row += 1

            current_date += timedelta(days=1)

    def _write_device_sheet(self, worksheet, records, cell_format, red_format):
        row = 1
        for record in records:
            timestamp = fields.Datetime.context_timestamp(self, record.timestamp)
            current_date = timestamp.date()
            hour = timestamp.hour
            shift_period = "Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 17 else "Evening"

            # Determine display name (employee name or PIN)
            device_user = self.env['device.user'].search([
                ('pin', '=', record.pin),
                ('device_id', '=', record.device_id.id)
            ], limit=1)

            # Show PIN with name if available
            if device_user and device_user.name:
                display_name = f"PIN: {record.pin} - {device_user.name}"
            elif record.mapped_employee_id:
                display_name = f"PIN: {record.pin} - {record.mapped_employee_id.name}"
            else:
                display_name = f"PIN: {record.pin}"

            # Determine status based on PIN and device
            prev_record = self.env['attendance.record'].search([
                ('pin', '=', record.pin),
                ('device_id', '=', record.device_id.id),
                ('timestamp', '<', record.timestamp),
                ('timestamp', '>=', datetime.combine(current_date, time.min))
            ], order='timestamp desc', limit=1)

            status = "Check In" if not prev_record else "Check Out"

            worksheet.write(row, 0, display_name, cell_format)
            worksheet.write(row, 1, current_date.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 2, current_date.strftime('%A'), cell_format)
            worksheet.write(row, 3, timestamp.strftime('%H:%M'), cell_format)
            worksheet.write(row, 4, record.device_id.name, cell_format)
            worksheet.write(row, 5, status, cell_format)
            worksheet.write(row, 6, shift_period, cell_format)
            row += 1

    def _write_pin_sheet(self, worksheet, records, cell_format, red_format):
        row = 1
        current_date = self.start_date

        # Get user info for this pin
        pin = records[0].pin if records else None
        if not pin:
            # Handle case where no records are found
            worksheet.merge_range(row, 0, row, 5, "No attendance records found for this PIN", red_format)
            return

        device_user = self.env['device.user'].search([('pin', '=', pin)], limit=1) if pin else False
        employee_name = device_user.employee_id.name if device_user and device_user.employee_id else ""
        user_name = device_user.name if device_user else ""

        # Add a header with employee/user information
        if pin:
            worksheet.merge_range(row, 0, row, 5, f"PIN: {pin}", cell_format)
            row += 1
            if employee_name:
                worksheet.merge_range(row, 0, row, 5, f"Employee: {employee_name}", cell_format)
                row += 1
            if user_name and user_name != employee_name:
                worksheet.merge_range(row, 0, row, 5, f"User Name: {user_name}", cell_format)
                row += 1
            # Empty row for better readability
            row += 1

        while current_date <= self.end_date:
            day_records = records.filtered(lambda r: r.timestamp.date() == current_date)

            if day_records:
                first_row = True
                for record in day_records:
                    if first_row:
                        worksheet.write(row, 0, current_date.strftime('%Y-%m-%d'), cell_format)
                        worksheet.write(row, 1, current_date.strftime('%A'), cell_format)
                        first_row = False
                    else:
                        worksheet.write(row, 0, '', cell_format)
                        worksheet.write(row, 1, '', cell_format)

                    timestamp = fields.Datetime.context_timestamp(self, record.timestamp)
                    hour = timestamp.hour
                    shift_period = "Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 17 else "Evening"

                    # Determine status based on PIN and device
                    prev_record = self.env['attendance.record'].search([
                        ('pin', '=', record.pin),
                        ('device_id', '=', record.device_id.id),
                        ('timestamp', '<', record.timestamp),
                        ('timestamp', '>=', datetime.combine(current_date, time.min))
                    ], order='timestamp desc', limit=1)

                    status = "Check In" if not prev_record else "Check Out"

                    worksheet.write(row, 2, timestamp.strftime('%H:%M'), cell_format)
                    worksheet.write(row, 3, record.device_id.name, cell_format)
                    worksheet.write(row, 4, status, cell_format)
                    worksheet.write(row, 5, shift_period, cell_format)
                    row += 1
            elif self.show_all_days:
                worksheet.write(row, 0, current_date.strftime('%Y-%m-%d'), cell_format)
                worksheet.write(row, 1, current_date.strftime('%A'), cell_format)
                for col in range(2, 6):
                    worksheet.write(row, col, '-', red_format)
                row += 1

            current_date += timedelta(days=1)

    def _write_device_pin_sheet(self, worksheet, records, cell_format, red_format, start_row):
        row = start_row
        for record in records:
            timestamp = fields.Datetime.context_timestamp(self, record.timestamp)
            current_date = timestamp.date()
            hour = timestamp.hour
            shift_period = "Morning" if 5 <= hour < 12 else "Afternoon" if 12 <= hour < 17 else "Evening"

            # Determine status
            prev_record = self.env['attendance.record'].search([
                ('pin', '=', record.pin),
                ('device_id', '=', record.device_id.id),
                ('timestamp', '<', record.timestamp),
                ('timestamp', '>=', datetime.combine(current_date, time.min))
            ], order='timestamp desc', limit=1)

            status = "Check In" if not prev_record else "Check Out"

            worksheet.write(row, 0, current_date.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 1, current_date.strftime('%A'), cell_format)
            worksheet.write(row, 2, timestamp.strftime('%H:%M'), cell_format)
            worksheet.write(row, 3, status, cell_format)
            worksheet.write(row, 4, shift_period, cell_format)
            row += 1

    def export_pdf(self):
        data = {
            'doc_ids': self.ids,
            'doc_model': 'attendance.record.report.wizard',
            'docs': self,
            'datetime': datetime,
            'timedelta': timedelta,
        }
        return self.env.ref('an_push_attendance.action_attendance_record_report_pdf').report_action(self,
                                                                                                    data=data)
