from odoo import http
from odoo.http import request, Response
from datetime import datetime
import logging
import re

_logger = logging.getLogger(__name__)


class PushAttendanceController(http.Controller):

    def _is_device_blocked(self, SN, device=None):
        """
        Check if a device should be blocked from communication.
        Returns tuple (is_blocked, reason)
        """
        # Check blocked serial numbers in system parameters
        blocked_sns = request.env['ir.config_parameter'].sudo().get_param(
            'an_push_attendance.blocked_serial_numbers', ''
        )
        if blocked_sns:
            blocked_list = [s.strip() for s in blocked_sns.split(',') if s.strip()]
            if SN in blocked_list:
                _logger.warning(f"Device {SN} is in blocked serial numbers list - ignoring request")
                return True, "blocked_serial"

        # If device exists, check its state
        if device:
            if device.device_state == 'inactive':
                _logger.warning(f"Device {SN} is inactive - ignoring request")
                return True, "inactive"
            # active field is computed from device_state, but double-check
            if not device.active:
                _logger.warning(f"Device {SN} is archived - ignoring request")
                return True, "archived"

        return False, None

    def _auto_create_device(self, SN):
        """
        Helper method to immediately create and configure a new device
        This happens in real-time during the HTTP handshake, not via cron job
        """

        try:
            # Get default timezone from system using the model method
            default_tz = request.env['attendance.device'].sudo()._get_default_timezone()
            
            # Get a default location or create one if none exists
            location = request.env['hr.work.location'].sudo().search([], limit=1)
            if not location:
                # Create a default location if none exists
                try:
                    location = request.env['hr.work.location'].sudo().create({
                        'name': 'Main Location',
                        'address_id': request.env.company.partner_id.id,
                        'active': True,
                    })

                except Exception as e:
                    # Handle exception but continue
                    pass
            
            # Determine device type based on request path and SN
            device_type = 'zk'  # Default to ZKTeco
            
            # Check URL for ESSL endpoints
            request_path = request.httprequest.path
            if '.aspx' in request_path:
                device_type = 'essl'  # Set as ESSL device if .aspx in URL

            # Serial number check for ESSL
            elif SN and (SN.startswith('BRM') or SN.startswith('ESSL')):
                device_type = 'essl'

            

            
            # Create new device immediately
            device = request.env['attendance.device'].sudo().create({
                'name': f'Device {SN}',
                'serial_number': SN,
                'device_state': 'draft',
                'location': location.id if location else False,
                'device_time_zone': default_tz,
                'is_auto_created': True,
                'device_type': device_type,
                'last_handshake': datetime.now(),  # Set the handshake time immediately
            })
            
            # Immediately run auto-configuration
            if device:
                device.auto_configure_device(SN)
                
                # Try to send notification to administrators using sudo to avoid permission issues
                try:
                    # Use sudo() to bypass access rights when getting the admin group
                    admin_group = request.env.ref('an_push_attendance.group_attendance_devices_admin', raise_if_not_found=False)
                    if admin_group:
                        # Get admin users with sudo to bypass access rights
                        admin_users = admin_group.sudo().users
                        if admin_users:
                            device_url = f'/web#id={device.id}&model=attendance.device&view_type=form'
                            notification_vals = {
                                'subject': f"New Attendance Device Detected: {SN}",
                                'body_html': f"""
                                    <p>A new attendance device has been automatically registered in the system.</p>
                                    <ul>
                                        <li><strong>Serial Number:</strong> {SN}</li>
                                        <li><strong>Device Type:</strong> {device_type.upper()}</li>
                                        <li><strong>Status:</strong> Active</li>
                                        <li><strong>Date Detected:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</li>
                                    </ul>
                                    <p>Please <a href="{device_url}">click here</a> to view and configure this device.</p>
                                    <p><strong>Note:</strong> The device has been automatically configured and is ready for review.</p>
                                """,
                                'email_from': request.env.company.email or 'noreply@example.com',
                                'email_to': ','.join(user.email for user in admin_users if user.email),
                                'auto_delete': False,
                            }
                            request.env['mail.mail'].sudo().create(notification_vals).send()
                except Exception as e:
                    # If there's an error with notifications, log it but continue
                    import traceback
                    traceback.print_exc()
            

            return device
        except Exception as e:

            return False

    @http.route('/iclock/cdata', type='http', auth='public', methods=['GET', 'POST'], csrf=False)
    def returned_data_from_device(self, SN, **kw):
        method = request.httprequest.method
        table = kw.get('table', None)

        # Enhanced logging for debugging
        _logger.info(f"Device request: {method} /iclock/cdata for SN={SN}, table={table}, params={kw}")

        # Log client IP and headers for debugging
        client_ip = request.httprequest.remote_addr
        headers = dict(request.httprequest.headers)
        _logger.info(f"Client IP: {client_ip}, Headers: {headers}")

        # Check if serial number is in blocked list BEFORE even looking up device
        is_blocked, reason = self._is_device_blocked(SN)
        if is_blocked:
            _logger.warning(f"Blocked device {SN} (reason: {reason}) - returning empty response")
            return Response("OK")  # Return OK to prevent device from retrying

        try:
            data = request.httprequest.data.decode('utf-8')
            _logger.info(f"Decoded data (utf-8): {data[:500]}" + ("..." if len(data) > 500 else ""))
        except Exception:
            try:
                data = request.httprequest.data.decode('gb18030')
                _logger.info(f"Decoded data (gb18030): {data[:500]}" + ("..." if len(data) > 500 else ""))
            except Exception as e:
                _logger.error(f"Error decoding data: {str(e)}")
                data = ""

        # Find or create the device
        device = request.env['attendance.device'].sudo().search([('serial_number', '=', SN)], limit=1)

        # Check if existing device is blocked (inactive/archived)
        if device:
            is_blocked, reason = self._is_device_blocked(SN, device)
            if is_blocked:
                _logger.warning(f"Blocked device {SN} (reason: {reason}) - returning empty response")
                return Response("OK")

        if not device and method == 'GET':
            try:
                # This is our first contact with this device, try to auto-create it
                _logger.info(f"Auto-creating device with SN={SN}")
                device = self._auto_create_device(SN)
                if not device:
                    _logger.error(f"Failed to auto-create device with SN={SN}")
                    return request.make_response('Could not create device', headers=[('Content-Type', 'text/plain')])
            except Exception as e:
                _logger.error(f"Exception during device auto-creation: {str(e)}")
                return request.make_response('Error creating device', headers=[('Content-Type', 'text/plain')])

        if method == 'GET':
            if device:
                _logger.info(f"Generating response for device {device.name} (SN: {SN})")
                response_value = device.get_response_value()
                _logger.info(f"Response value: {response_value}")
                headers = [
                    ('Content-Type', 'text/plain'),
                    ('Content-Length', str(len(response_value)))
                ]
                return request.make_response(response_value, headers=headers)
            else:
                _logger.error(f"Device not found for SN={SN}")
                return request.make_response('Device not found', headers=[('Content-Type', 'text/plain')])
        else:  # POST method
            if not device:
                # Try to auto-create device for POST requests too
                _logger.info(f"Auto-creating device for POST request with SN={SN}")
                device = self._auto_create_device(SN)
                if not device:
                    _logger.error(f"Failed to auto-create device for POST request with SN={SN}")
                    return Response("ERROR=1")
            
            # Use device.process_data_from_device directly on the device object, not on the model
            _logger.info(f"Processing data from device {device.name} (SN: {SN}), table={table}")
            
            # Update device info from request parameters first
            device._update_device_info_from_request()
            
            # Special handling for options table
            if table and table.lower() == 'options':
                _logger.info(f"Special handling for options table data from device {device.name} (SN: {SN})")
                res = device._process_options_data(data)
                _logger.info(f"Response to device after processing options: {res}")
                return Response(res)
            
            # Process other tables
            res = device.process_data_from_device(method, SN, data, table)
            _logger.info(f"Response to device: {res}")
            return Response(res)
            
    @http.route('/iclock/getrequest', type='http', auth='public', methods=['GET'], csrf=False)
    def getrequest(self, SN, **kw):
        _logger.info(f"Device request: GET /iclock/getrequest for SN={SN}, params={kw}")

        # Check if serial number is in blocked list BEFORE even looking up device
        is_blocked, reason = self._is_device_blocked(SN)
        if is_blocked:
            _logger.warning(f"Blocked device {SN} (reason: {reason}) - returning OK")
            return Response("OK")

        device = request.env['attendance.device'].sudo().search([('serial_number', '=', SN)], limit=1)

        # Check if existing device is blocked (inactive/archived)
        if device:
            is_blocked, reason = self._is_device_blocked(SN, device)
            if is_blocked:
                _logger.warning(f"Blocked device {SN} (reason: {reason}) - returning OK")
                return Response("OK")

        # If device doesn't exist, auto-create it in draft state
        if not device:
            _logger.info(f"Auto-creating device with SN={SN} from getrequest endpoint")
            device = self._auto_create_device(SN)
            if not device:
                _logger.error(f"Failed to auto-create device with SN={SN}")
                return Response("ERROR")
        
        if device:
            # Update the last_handshake field with the current timestamp
            device.sudo().write({'last_handshake': datetime.now()})
            _logger.info(f"Updated last_handshake for device {device.name} (SN: {SN})")
            
            # Log all pending commands for this device
            all_commands = request.env['device.command'].sudo().search([('device_id', '=', device.id), ('status', '=', 'sent')])
            _logger.info(f"Device {device.name} has {len(all_commands)} pending commands")

            # Get the oldest pending command that should be retried
            command = request.env['device.command'].sudo().search([('device_id', '=', device.id), ('status', '=', 'sent')], order='create_date asc', limit=1)
            if command:
                # Check if command should be retried (hasn't exceeded max retries)
                if command.should_retry():
                    # Track this send attempt
                    command.mark_as_sent()
                    response = f"C:{command.id}:{command.command}"
                    _logger.info(f"Sending command to device (attempt {command.retry_count}/{command.max_retries}): {response[:100]}...")
                    return Response(response)
                else:
                    # Command exceeded retries, try next one
                    _logger.warning(f"Command {command.id} failed after max retries, checking for next command")
                    next_command = request.env['device.command'].sudo().search([
                        ('device_id', '=', device.id),
                        ('status', '=', 'sent'),
                        ('id', '!=', command.id)
                    ], order='create_date asc', limit=1)
                    if next_command and next_command.should_retry():
                        next_command.mark_as_sent()
                        response = f"C:{next_command.id}:{next_command.command}"
                        _logger.info(f"Sending next command to device: {response[:100]}...")
                        return Response(response)
            else:
                _logger.info(f"No pending commands for device {device.name} (SN: {SN})")

        return Response("OK")

    @http.route('/iclock/getrequest.aspx', type='http', auth='public', methods=['GET'], csrf=False)
    def getrequest_aspx(self, SN, **kw):
        """Handle ESSL devices that use .aspx extension"""


        
        # Reuse the existing getrequest logic
        return self.getrequest(SN, **kw)

    @http.route('/iclock/devicecmd', type='http', auth='public', methods=['POST'], csrf=False)
    def returned_cmd_from_device(self, SN, **kw):
        _logger.info(f"Device command response: POST /iclock/devicecmd for SN={SN}, params={kw}")

        # Check if serial number is in blocked list BEFORE even looking up device
        is_blocked, reason = self._is_device_blocked(SN)
        if is_blocked:
            _logger.warning(f"Blocked device {SN} (reason: {reason}) - returning OK")
            return Response("OK")
        
        try:
            data = request.httprequest.data.decode('utf-8')
            _logger.info(f"Command response data (utf-8): {data[:500]}" + ("..." if len(data) > 500 else ""))
        except Exception:
            try:
                data = request.httprequest.data.decode('gb18030')
                _logger.info(f"Command response data (gb18030): {data[:500]}" + ("..." if len(data) > 500 else ""))
            except Exception as e:
                _logger.error(f"Error decoding command response data: {str(e)}")
                data = ""
        
        device = request.env['attendance.device'].sudo().search([('serial_number', '=', SN)], limit=1)

        # Check if existing device is blocked (inactive/archived)
        if device:
            is_blocked, reason = self._is_device_blocked(SN, device)
            if is_blocked:
                _logger.warning(f"Blocked device {SN} (reason: {reason}) - returning OK")
                return Response("OK")

        # If device doesn't exist, auto-create it
        if not device:
            _logger.info(f"Auto-creating device with SN={SN} from devicecmd endpoint")
            device = self._auto_create_device(SN)
            if not device:
                _logger.error(f"Failed to auto-create device with SN={SN}")
                return Response("ERROR")

        # We have INFO data from the device, process it directly
        if 'INFO' in data:
            _logger.info(f"Processing INFO data from device {device.name} (SN: {SN})")
            device.process_device_info(data)
            _logger.info(f"INFO data processed successfully for device {device.name}")
        
        # Find the command ID if it's included in the response
        cmd_id = None
        return_code = None

        # Try format: ID=383&Return=-1002&CMD= (URL parameter format)
        if 'ID=' in data:
            try:
                id_match = re.search(r'ID=(\d+)', data)
                if id_match:
                    cmd_id = int(id_match.group(1))
                    _logger.info(f"Command ID extracted from URL params: {cmd_id}")
                return_match = re.search(r'Return=(-?\d+)', data)
                if return_match:
                    return_code = int(return_match.group(1))
                    _logger.info(f"Return code extracted: {return_code}")
            except Exception as e:
                _logger.error(f"Error extracting command ID from URL params: {str(e)}")

        # Try format: C:ID:OK or C:ID:ERROR
        elif data.startswith("C:"):
            try:
                parts = data.split(":")
                if len(parts) >= 2:
                    cmd_id = int(parts[1])
                    _logger.info(f"Command ID extracted from C: format: {cmd_id}")
            except Exception as e:
                _logger.error(f"Error extracting command ID from C: format: {str(e)}")
        
        # Determine status based on return code
        status = 'received'
        if return_code is not None:
            if return_code == 0:
                status = 'received'  # Success
            else:
                status = 'failed'  # Non-zero return code indicates failure
                _logger.warning(f"Command failed with return code: {return_code}")

        # Update command log if exists
        if cmd_id:
            command_log = request.env['device.command'].sudo().browse(cmd_id)
            if command_log.exists():
                _logger.info(f"Updating command log ID {cmd_id} with response data, status={status}, return_code={return_code}")
                command_log.update_command(data, status, return_code)
        else:
            # Fallback to latest command if no ID in response
            command_log = request.env['device.command'].sudo().search([('device_id', '=', device.id)], order='create_date desc', limit=1)
            if command_log:
                _logger.info(f"Updating latest command log ID {command_log.id} with response data, status={status}, return_code={return_code}")
                command_log.update_command(data, status, return_code)
            
        return Response("OK")

    @http.route('/iclock/devicecmd.aspx', type='http', auth='public', methods=['POST'], csrf=False)
    def returned_cmd_from_device_aspx(self, SN, **kw):
        """Handle ESSL devices that use .aspx extension"""


        
        # Reuse the existing devicecmd logic
        return self.returned_cmd_from_device(SN, **kw)

    @http.route('/iclock/cdata.aspx', type='http', auth='public', methods=['GET', 'POST'], csrf=False)
    def returned_data_from_device_aspx(self, SN, **kw):
        """Handle ESSL devices that use .aspx extension"""


        
        # For ESSL devices, make sure to set device_type to 'essl' if device exists
        device = request.env['attendance.device'].sudo().search([('serial_number', '=', SN)], limit=1)
        if device and device.device_type != 'essl':
            device.write({'device_type': 'essl'})

            
        # Reuse the existing cdata logic
        return self.returned_data_from_device(SN, **kw)
