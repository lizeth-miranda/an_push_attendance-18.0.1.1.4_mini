from odoo import models, fields, api
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)


class DeviceCommand(models.Model):
    _name = 'device.command'
    _description = 'Device Command'
    _order = 'create_date desc'

    device_id = fields.Many2one('attendance.device', string='Device', required=True)
    command = fields.Char(string='Command', required=True)
    status = fields.Selection([
        ('sent', 'Sent'),
        ('received', 'Received'),
        ('failed', 'Failed'),
        ('timeout', 'Timeout'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='sent')
    result = fields.Text(string='Result')
    return_code = fields.Integer(string='Return Code', help='Return code from device (0=success, negative=error)')
    retry_count = fields.Integer(string='Retry Count', default=0)
    max_retries = fields.Integer(string='Max Retries', default=3)
    last_sent = fields.Datetime(string='Last Sent Time')
    timeout_minutes = fields.Integer(string='Timeout (minutes)', default=5)
    error_message = fields.Char(string='Error Message')

    @api.model
    def create_command(self, device, command):
        # Check for existing pending command
        existing_command = self.search([
            ('device_id', '=', device.id),
            ('command', '=', command),
            ('status', '=', 'sent')
        ], limit=1)

        if existing_command:
            return existing_command

        return self.create({
            'device_id': device.id,
            'command': command,
            'status': 'sent',
        })

    def update_command(self, result, status, return_code=None):
        """Update command with result and status"""
        vals = {
            'result': result,
            'status': status,
        }
        if return_code is not None:
            vals['return_code'] = return_code
            # Map common error codes to messages
            error_messages = {
                -1001: 'User does not exist on device',
                -1002: 'User does not exist (cannot update fingerprint)',
                -1003: 'Invalid data format',
                -1004: 'Device storage full',
                -1005: 'Duplicate record',
            }
            if return_code < 0:
                vals['error_message'] = error_messages.get(return_code, f'Device error code: {return_code}')

        self.write(vals)
        _logger.info(f"Command {self.id} updated: status={status}, return_code={return_code}")

    def mark_as_sent(self):
        """Mark command as sent and increment retry count"""
        self.write({
            'last_sent': datetime.now(),
            'retry_count': self.retry_count + 1,
        })
        _logger.info(f"Command {self.id} sent (attempt {self.retry_count + 1}/{self.max_retries})")

    def should_retry(self):
        """Check if command should be retried"""
        if self.status != 'sent':
            return False
        if self.retry_count >= self.max_retries:
            _logger.warning(f"Command {self.id} exceeded max retries ({self.max_retries})")
            self.write({
                'status': 'failed',
                'error_message': f'Exceeded max retries ({self.max_retries})',
            })
            return False
        return True

    def action_cancel(self):
        """Cancel a pending command"""
        self.write({
            'status': 'cancelled',
            'error_message': 'Cancelled by user',
        })

    def action_retry(self):
        """Reset command for retry"""
        self.write({
            'status': 'sent',
            'retry_count': 0,
            'result': None,
            'return_code': None,
            'error_message': None,
            'last_sent': None,
        })

    @api.model
    def cleanup_old_commands(self):
        """Cleanup old commands periodically"""
        timeout_threshold = datetime.now() - timedelta(days=7)
        old_commands = self.search([
            ('create_date', '<', timeout_threshold),
            ('status', 'in', ['received', 'failed', 'timeout', 'cancelled'])
        ])
        old_commands.unlink()

    @api.model
    def check_timeouts(self):
        """Check for timed out commands"""
        for command in self.search([('status', '=', 'sent')]):
            timeout_time = command.create_date + timedelta(minutes=command.timeout_minutes)
            if datetime.now() > timeout_time:
                command.write({
                    'status': 'timeout',
                    'result': 'Command timed out',
                    'error_message': 'No response from device within timeout period',
                })

    @api.model
    def cancel_stuck_commands(self, device_id=None, older_than_minutes=30):
        """Cancel commands that have been stuck in 'sent' status for too long"""
        domain = [
            ('status', '=', 'sent'),
            ('create_date', '<', datetime.now() - timedelta(minutes=older_than_minutes)),
        ]
        if device_id:
            domain.append(('device_id', '=', device_id))

        stuck_commands = self.search(domain)
        for cmd in stuck_commands:
            cmd.write({
                'status': 'failed',
                'error_message': f'Command stuck for more than {older_than_minutes} minutes',
            })
            _logger.warning(f"Cancelled stuck command {cmd.id}: {cmd.command[:50]}...")

        return len(stuck_commands)