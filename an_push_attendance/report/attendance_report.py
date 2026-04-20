from odoo import models, api
from datetime import datetime, timedelta, time


class AttendanceRecordReport(models.AbstractModel):
    _name = 'report.an_push_attendance.report_attendance'
    _description = 'Attendance Record Report'

    def get_date_range(self, start_date, end_date):
        delta = end_date - start_date
        dates = []
        for i in range(delta.days + 1):
            dates.append(start_date + timedelta(days=i))
        return dates

    def get_attendance_records(self, employee, date):
        return self.env['attendance.record'].search([
            ('mapped_employee_id', '=', employee.id),
            ('timestamp', '>=', datetime.combine(date, time.min)),
            ('timestamp', '<=', datetime.combine(date, time.max))
        ], order='timestamp asc')

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['attendance.record.report.wizard'].browse(docids)
        company = self.env.company

        return {
            'doc_ids': docids,
            'doc_model': 'attendance.record.report.wizard',
            'docs': docs,
            'time': time,
            'datetime': datetime,
            'timedelta': timedelta,
            'get_date_range': self.get_date_range,
            'get_attendance_records': self.get_attendance_records,
            'company': company,
        }
