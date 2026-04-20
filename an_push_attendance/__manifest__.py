# -*- coding: utf-8 -*-
{
    'name': 'ZKTeco, ESSL & ADMS Push Attendance Integration - ربط مباشر مع اجهزة البصمة',
    'summary': 'Real-time ZKTeco, ESSL & ADMS Push Protocol Integration - BioTime Replacement - No IP/DNS Required',
    'description': """Real-time attendance tracking with ZKTeco, ESSL and any device supporting ADMS Push SDK - Complete BioTime Replacement - No IP or DNS configuration required!

Key Features:
* Real-time attendance tracking without IP/DNS configuration
* Support for ZKTeco Push Protocol devices
* Full ESSL biometric device integration
* Compatible with any device supporting ADMS Push SDK
* Perfect BioTime software replacement
* Automatic employee synchronization
* Real-time attendance logging
* Fingerprint and face template management
* Advanced biometric verification policies
* Device command management
* Multi-device support
* Batch attendance processing
* Detailed operation logging
* Advanced security features""",
    'category': 'Human Resources/Attendance',
    'version': '18.0.1.1.4',
    'author': 'Ahmed Nour',
    'website': 'https://odoosa.net',
    'license': 'LGPL-3',
    'support': 'ahmednour@outlook.com',
    'maintainer': 'Ahmed Nour <ahmednour@outlook.com>',
    'price': 350,
    'currency': 'USD',
    # Simplify images to just banner image which is standard in Odoo 18
    'images': ['static/description/banner.png'],
    'depends': ['base', 'hr', 'hr_attendance', 'bus'],
    'data': [
        # Security files first
        'security/security.xml',
        'security/ir.model.access.csv',
        
        # Data files
        'data/ir_sequence_data.xml',
        'data/ir_cron_data.xml',
        'data/cron_data.xml',
        'data/attendance_record_actions.xml',
        'data/device_server_actions.xml',
        'data/attendance_process_cron.xml',
        'data/attendance_config_settings_data.xml',
        
        # Views with action definitions first
        'views/attendance_device_views.xml',
        'views/attendance_record_views.xml',
        'views/attendance_process_views.xml',
        'views/biometric_data_views.xml',
        'views/config_settings_views.xml',
        'views/device_command_views.xml',
        'views/device_user_views.xml',
        'views/face_template_views.xml',
        'views/fingerprint_template_views.xml',
        'views/fp_status_policy_views.xml',
        'views/operation_log_views.xml',
        'views/resource_calendar_views.xml',
        'views/user_picture_views.xml',
        'views/hr_employee_views.xml',
        'views/attendance_dashboard_views.xml',

        # Report files
        'report/attendance_record_report_template.xml',

        # Menu items - must be loaded before wizards that reference menus
        'views/menu_items.xml',

        # Wizard views (reference menu_attendance_devices_root from menu_items.xml)
        'wizard/attendance_recheck_wizard_views.xml',
        'wizard/attendance_record_report_wizard_views.xml',

        # Additional menus that depend on parent menus
        'views/biometric_data_menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'an_push_attendance/static/src/js/**/*',
            'an_push_attendance/static/src/css/**/*',
        ],
    },
    'pre_init_hook': 'pre_init_hook',
    'post_init_hook': 'post_init_hook',
    'pre_uninstall_hook': 'pre_uninstall_hook',
    'installable': True,
    'application': True,
    'auto_install': False,
    'demo': [],
    # Remove live_test_url which may not be supported in Odoo 18
}
