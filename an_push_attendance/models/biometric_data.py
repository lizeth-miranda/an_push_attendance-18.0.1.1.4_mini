from odoo import models, fields, api


class BiometricData(models.Model):
    _name = 'biometric.data'
    _description = 'Biometric Data'
    _order = 'create_date desc'

    device_id = fields.Many2one('attendance.device', string='Device', required=True, ondelete='cascade')
    user_id = fields.Many2one('device.user', string='User', required=True, ondelete='cascade')
    bio_type = fields.Char(string='Biometric Type', required=True)
    no = fields.Integer(string='No', default=0, help='Biometric slot number (e.g., finger index 0-9)')
    template = fields.Binary(string='Template', attachment=True)
    template_size = fields.Integer(string='Template Size')
    valid = fields.Boolean(string='Valid', default=True)
    major_ver = fields.Integer(string='Major Version', default=0, help='Algorithm major version')
    minor_ver = fields.Integer(string='Minor Version', default=0, help='Algorithm minor version')
    format = fields.Char(string='Format', default='0', help='Template format')
    create_date = fields.Datetime(string='Created On', readonly=True)
    write_date = fields.Datetime(string='Last Updated On', readonly=True)

    _sql_constraints = [
        ('unique_biometric_data',
         'UNIQUE(device_id, user_id, bio_type, no)',
         'Biometric data for this type and number already exists for this user!'),
    ]

    @api.model
    def get_bio_type_display(self):
        """Get user-friendly display for biometric type (ZKTeco BIODATA Type values)"""
        return {
            '1': 'Fingerprint',
            '2': 'Face',
            '3': 'Voiceprint',
            '4': 'Iris',
            '5': 'Retina',
            '6': 'Palm Print',
            '7': 'Finger Vein',
            '8': 'Palm Vein',
            '9': 'Face',
            'FP': 'Fingerprint',
            'FACE': 'Face',
            'FINGER': 'Fingerprint',
            'PALM': 'Palm',
        } 