from odoo import models, fields, api


class DeviceUser(models.Model):
    _name = 'device.user'
    _description = 'Device User Info'

    device_id = fields.Many2one('attendance.device', string='Device', required=True)
    pin = fields.Char(string='PIN', required=True)
    name = fields.Char(string='Name')
    employee_id = fields.Many2one('hr.employee', string='Employee')
    privilege = fields.Integer(string='Privilege')
    password = fields.Char(string='Password')
    card = fields.Char(string='Card')
    group = fields.Char(string='Group')
    time_zone = fields.Char(string='Time Zone')
    verify = fields.Integer(string='Verify')
    vice_card = fields.Char(string='Vice Card')
    post_data = fields.Text(string='POST Data', readonly=True)

    fingerprint_template_ids = fields.One2many('fingerprint.template', 'user_id', string='Fingerprint Templates')
    attendance_record_ids = fields.One2many('attendance.record', compute='_compute_attendance_records',
                                            string='Attendance Records')

    # Smart button counts
    fingerprint_count = fields.Integer(compute='_compute_fingerprint_count', string='Fingerprints')
    face_template_count = fields.Integer(compute='_compute_face_template_count', string='Face Templates')
    biometric_data_count = fields.Integer(compute='_compute_biometric_data_count', string='Biometric Data')
    picture_count = fields.Integer(compute='_compute_picture_count', string='Pictures')
    attendance_count = fields.Integer(compute='_compute_attendance_count', string='Attendance')

    _sql_constraints = [
        ('unique_device_pin',
         'UNIQUE(device_id, pin)',
         'User with this PIN already exists on this device!'),
    ]

    def _compute_fingerprint_count(self):
        for user in self:
            if not isinstance(user.id, int):
                user.fingerprint_count = 0
                continue
            user.fingerprint_count = self.env['fingerprint.template'].search_count([
                ('user_id', '=', user.id)
            ])

    def _compute_face_template_count(self):
        for user in self:
            if not isinstance(user.id, int):
                user.face_template_count = 0
                continue
            user.face_template_count = self.env['face.template'].search_count([
                ('user_id', '=', user.id)
            ])

    def _compute_biometric_data_count(self):
        for user in self:
            if not isinstance(user.id, int):
                user.biometric_data_count = 0
                continue
            user.biometric_data_count = self.env['biometric.data'].search_count([
                ('user_id', '=', user.id)
            ])

    def _compute_picture_count(self):
        for user in self:
            if not isinstance(user.id, int):
                user.picture_count = 0
                continue
            user.picture_count = self.env['user.picture'].search_count([
                ('user_id', '=', user.id)
            ])

    def _compute_attendance_count(self):
        for user in self:
            if not isinstance(user.id, int):
                user.attendance_count = 0
                continue
            user.attendance_count = self.env['attendance.record'].search_count([
                ('device_id', '=', user.device_id.id),
                ('pin', '=', user.pin)
            ])

    @api.depends('pin')
    def _compute_attendance_records(self):
        for user in self:
            user.attendance_record_ids = self.env['attendance.record'].search([('pin', '=', user.pin)])

    def action_view_fingerprint_templates(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Fingerprint Templates',
            'view_mode': 'list,form',
            'res_model': 'fingerprint.template',
            'domain': [('user_id', '=', self.id)],
            'context': {'default_user_id': self.id},
        }

    def action_view_face_templates(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Face Templates',
            'view_mode': 'list,form',
            'res_model': 'face.template',
            'domain': [('user_id', '=', self.id)],
            'context': {'default_user_id': self.id},
        }

    def action_view_biometric_data(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Biometric Data',
            'view_mode': 'list,form',
            'res_model': 'biometric.data',
            'domain': [('user_id', '=', self.id)],
            'context': {'default_user_id': self.id},
        }

    def action_view_pictures(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'User Pictures',
            'view_mode': 'kanban,list,form',
            'res_model': 'user.picture',
            'domain': [('user_id', '=', self.id)],
            'context': {'default_user_id': self.id},
        }

    def action_view_attendance_records(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Attendance Records',
            'view_mode': 'list,form',
            'res_model': 'attendance.record',
            'domain': [('device_id', '=', self.device_id.id), ('pin', '=', self.pin)],
            'context': {'create': False},
        }

    def create_user_info(self, device, user_info, data):
        user_data = {}
        lines = data.split('\n')
        for line in lines:
            if '=' in line:
                key, value = line.split('=', 1)
                user_data[key.strip()] = value.strip()

        pin = user_data.get('PIN')
        if not pin:
            return

        existing_user = self.search([('device_id', '=', device.id), ('pin', '=', pin)], limit=1)
        if existing_user:
            existing_user.write({
                'name': user_data.get('Name'),
                'privilege': int(user_data.get('Privilege', 0)),
                'password': user_data.get('Password'),
                'card': user_data.get('Card'),
                'group': user_data.get('Group'),
                'time_zone': user_data.get('TimeZone'),
                'verify': int(user_data.get('Verify', 0)),
                'vice_card': user_data.get('ViceCard'),
                'post_data': user_info,
            })
        else:
            self.create({
                'device_id': device.id,
                'pin': pin,
                'name': user_data.get('Name'),
                'privilege': int(user_data.get('Privilege', 0)),
                'password': user_data.get('Password'),
                'card': user_data.get('Card'),
                'group': user_data.get('Group'),
                'time_zone': user_data.get('TimeZone'),
                'verify': int(user_data.get('Verify', 0)),
                'vice_card': user_data.get('ViceCard'),
                'post_data': user_info,
            })

    def map_device_users_to_employees(self):
        # IrConfigParam = self.env['ir.config_parameter']
        link = self.env['attendance.config.settings'].search([],limit=1)
        employee_link_field = link.employee_link_field if link else 'barcode'

        for user in self:
            if not user.employee_id:
                search_domain = [(employee_link_field, '=', user.pin)]
                employee = self.env['hr.employee'].search(search_domain, limit=1)
                if employee:
                    user.employee_id = employee

                    # Update attendance records
                    attendance_records = self.env['attendance.record'].search(
                        [('pin', '=', user.pin), ('device_id', '=', user.device_id.id)])
                    for record in attendance_records:
                        record.mapped_employee_id = employee
