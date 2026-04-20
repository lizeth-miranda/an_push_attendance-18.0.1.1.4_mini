from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import calendar
import threading
import logging

_logger = logging.getLogger(__name__)


class AttendanceRecheckWizard(models.TransientModel):
    _name = 'attendance.recheck.wizard'
    _description = 'Attendance Recheck Wizard'

    # Processing Options
    do_recheck = fields.Boolean(string='Recheck Attendance', default=True,
                              help='Recompute check-in/out status for attendance records')
    do_process = fields.Boolean(string='Process to Attendance Process', default=True,
                              help='Create attendance process records')
    do_hr_attendance = fields.Boolean(string='Process to HR Attendance', default=True,
                              help='Create HR attendance records')

    # Selection Type
    selection_type = fields.Selection([
        ('employee', 'Employees'),
        ('department', 'Department'),
        ('all', 'All Employees')
    ], string='Selection Type', required=True, default='employee')

    # Employee Fields
    employee_ids = fields.Many2many('hr.employee', string='Employees')
    department_id = fields.Many2one('hr.department', string='Department')

    # Date Fields
    date_selection = fields.Selection([
        ('month', 'Month'),
        ('custom', 'Custom Period')
    ], string='Date Selection', required=True, default='month')

    # Month Selection
    year = fields.Integer(string='Year', default=lambda self: fields.Date.today().year)
    month = fields.Selection([
        ('1', 'January'),
        ('2', 'February'),
        ('3', 'March'),
        ('4', 'April'),
        ('5', 'May'),
        ('6', 'June'),
        ('7', 'July'),
        ('8', 'August'),
        ('9', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December')
    ], string='Month', default=lambda self: str(fields.Date.today().month))

    # Custom Period
    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')

    # Progress tracking fields
    state = fields.Selection([
        ('draft', 'Draft'),
        ('processing', 'Processing'),
        ('done', 'Done'),
        ('error', 'Error')
    ], default='draft')
    total_employees = fields.Integer()
    processed_employees = fields.Integer(default=0)
    current_employee_name = fields.Char()
    total_records = fields.Integer(default=0)
    errors_text = fields.Text()

    @api.onchange('selection_type')
    def _onchange_selection_type(self):
        self.employee_ids = False
        self.department_id = False

    @api.onchange('date_selection')
    def _onchange_date_selection(self):
        self.start_date = False
        self.end_date = False
        if self.date_selection == 'month':
            self._update_dates_from_month()

    @api.onchange('month', 'year')
    def _onchange_month_year(self):
        if self.date_selection == 'month':
            self._update_dates_from_month()

    def _update_dates_from_month(self):
        if self.month and self.year:
            month_int = int(self.month)
            # Get first day of selected month
            first_day = date(self.year, month_int, 1)
            # Get last day of selected month
            last_day = first_day + relativedelta(months=1, days=-1)

            self.start_date = first_day
            self.end_date = last_day

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for wizard in self:
            if wizard.start_date and wizard.end_date and wizard.start_date > wizard.end_date:
                raise ValidationError('Start date must be before end date')

    def _get_employees(self):
        if self.selection_type == 'employee':
            return self.employee_ids
        elif self.selection_type == 'department':
            if not self.department_id:
                raise ValidationError('Please select a department')
            return self.env['hr.employee'].search([('department_id', '=', self.department_id.id)])
        else:  # all employees
            return self.env['hr.employee'].search([('active', '=', True)])

    def action_recheck_period(self):
        self.ensure_one()

        if not self.start_date or not self.end_date:
            raise ValidationError('Please select valid dates')

        if not any([self.do_recheck, self.do_process, self.do_hr_attendance]):
            raise ValidationError('Please select at least one processing option')

        employees = self._get_employees()
        if not employees:
            raise ValidationError('No employees selected')

        # Store params and start background processing
        employee_ids = employees.ids
        self.write({
            'state': 'processing',
            'total_employees': len(employee_ids),
            'processed_employees': 0,
            'total_records': 0,
            'errors_text': False,
        })

        # Start background thread
        thread = threading.Thread(
            target=self._process_in_background,
            args=(
                self.id,
                employee_ids,
                str(self.start_date),
                str(self.end_date),
                self.do_recheck,
                self.do_process,
                self.do_hr_attendance,
                self.env.uid,
            ),
        )
        thread.daemon = True
        thread.start()

        # Return OWL client action to show progress
        return {
            'type': 'ir.actions.client',
            'tag': 'attendance_recheck_progress',
            'params': {
                'wizard_id': self.id,
                'total': len(employee_ids),
            },
        }

    def _process_in_background(self, wizard_id, employee_ids, start_date, end_date,
                                do_recheck, do_process, do_hr_attendance, uid):
        """Process employees in a background thread with progress notifications."""
        import time
        # Wait for main transaction to commit before we start
        time.sleep(1)

        db_registry = self.env.registry
        with db_registry.cursor() as new_cr:
            env = api.Environment(new_cr, uid, {})
            wizard = env['attendance.recheck.wizard'].browse(wizard_id)
            total_records = 0
            errors = []

            try:
                employees = env['hr.employee'].browse(employee_ids)
                total = len(employee_ids)

                for i, employee in enumerate(employees):
                    try:
                        records_count = env['attendance.record'].recheck_period(
                            employee.id,
                            start_date,
                            end_date,
                            do_recheck,
                            do_process,
                            do_hr_attendance,
                        )
                        total_records += records_count
                    except Exception as e:
                        # Rollback cursor after DB error to reset transaction state
                        new_cr.rollback()
                        errors.append(f"{employee.name}: {str(e)}")
                        _logger.warning("Recheck error for %s: %s", employee.name, e)

                    # Update wizard and send bus notification
                    wizard.invalidate_recordset()
                    wizard.write({
                        'processed_employees': i + 1,
                        'current_employee_name': employee.name,
                        'total_records': total_records,
                    })
                    env['bus.bus']._sendone(
                        env.user.partner_id,
                        'attendance_recheck_progress',
                        {
                            'wizard_id': wizard_id,
                            'progress': round((i + 1) / total * 100, 1),
                            'current': employee.name,
                            'processed': i + 1,
                            'total': total,
                            'records': total_records,
                            'status': 'processing',
                            'errors': errors[-5:],  # last 5 errors
                        },
                    )
                    new_cr.commit()

                # Done - send final notification
                wizard.invalidate_recordset()
                wizard.write({
                    'state': 'done',
                    'errors_text': '\n'.join(errors) if errors else False,
                })
                env['bus.bus']._sendone(
                    env.user.partner_id,
                    'attendance_recheck_progress',
                    {
                        'wizard_id': wizard_id,
                        'progress': 100,
                        'current': '',
                        'processed': total,
                        'total': total,
                        'records': total_records,
                        'status': 'done',
                        'errors': errors,
                    },
                )
                new_cr.commit()
                _logger.info(
                    "Recheck complete: %d employees, %d records, %d errors",
                    total, total_records, len(errors),
                )

            except Exception as e:
                _logger.exception("Recheck background processing failed")
                try:
                    new_cr.rollback()
                    wizard.invalidate_recordset()
                    wizard.write({
                        'state': 'error',
                        'errors_text': str(e),
                    })
                    env['bus.bus']._sendone(
                        env.user.partner_id,
                        'attendance_recheck_progress',
                        {
                            'wizard_id': wizard_id,
                            'progress': 0,
                            'current': '',
                            'processed': 0,
                            'total': len(employee_ids),
                            'records': total_records,
                            'status': 'error',
                            'errors': [str(e)],
                        },
                    )
                    new_cr.commit()
                except Exception:
                    _logger.exception("Failed to write error state")
