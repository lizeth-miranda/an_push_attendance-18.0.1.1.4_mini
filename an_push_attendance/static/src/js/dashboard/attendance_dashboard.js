/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart, onMounted } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { loadJS } from "@web/core/assets";

export class AttendanceDashboard extends Component {
    static template = "an_push_attendance.AttendanceDashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            data: null,
            loading: true,
        });

        onWillStart(async () => {
            await loadJS("/web/static/lib/Chart/Chart.js");
            await this.loadDashboardData();
        });

        onMounted(() => {
            this.renderCharts();
        });
    }

    async loadDashboardData() {
        try {
            const data = await this.orm.call(
                "attendance.dashboard",
                "get_dashboard_data",
                []
            );
            this.state.data = data;
            this.state.loading = false;
        } catch (error) {
            console.error("Error loading dashboard data:", error);
            this.state.loading = false;
        }
    }

    async refresh() {
        this.state.loading = true;
        await this.loadDashboardData();
        this.renderCharts();
    }

    renderCharts() {
        if (!this.state.data) return;

        // Attendance by Day Chart
        this.renderAttendanceChart();
        // Device Status Chart
        this.renderDeviceStatusChart();
    }

    renderAttendanceChart() {
        const canvas = document.getElementById('attendanceChart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        const data = this.state.data.attendance_by_day;

        // Destroy existing chart if exists
        if (this.attendanceChart) {
            this.attendanceChart.destroy();
        }

        this.attendanceChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: data.map(d => d.date),
                datasets: [{
                    label: 'Attendance Records',
                    data: data.map(d => d.count),
                    backgroundColor: 'rgba(54, 162, 235, 0.8)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 1,
                    borderRadius: 4,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    title: {
                        display: true,
                        text: 'Attendance - Last 7 Days',
                        font: {
                            size: 16,
                            weight: 'bold'
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1
                        }
                    }
                }
            }
        });
    }

    renderDeviceStatusChart() {
        const canvas = document.getElementById('deviceStatusChart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        const data = this.state.data.device_status;

        // Destroy existing chart if exists
        if (this.deviceStatusChart) {
            this.deviceStatusChart.destroy();
        }

        this.deviceStatusChart = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: data.map(d => d.status),
                datasets: [{
                    data: data.map(d => d.count),
                    backgroundColor: data.map(d => d.color),
                    borderWidth: 2,
                    borderColor: '#fff',
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    },
                    title: {
                        display: true,
                        text: 'Device Status',
                        font: {
                            size: 16,
                            weight: 'bold'
                        }
                    }
                },
                cutout: '60%'
            }
        });
    }

    // Navigation actions
    openDevices() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Devices',
            res_model: 'attendance.device',
            view_mode: 'kanban,list,form',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            target: 'current',
        });
    }

    openOnlineDevices() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Online Devices',
            res_model: 'attendance.device',
            view_mode: 'kanban,list,form',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            domain: [['status', '=', 'online']],
            target: 'current',
        });
    }

    openOfflineDevices() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Offline Devices',
            res_model: 'attendance.device',
            view_mode: 'kanban,list,form',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            domain: [['status', '=', 'offline']],
            target: 'current',
        });
    }

    openWarningDevices() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Warning Devices',
            res_model: 'attendance.device',
            view_mode: 'kanban,list,form',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            domain: [['status', '=', 'warning']],
            target: 'current',
        });
    }

    openTodayAttendance() {
        const today = new Date();
        const dateStr = today.toISOString().split('T')[0];
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Today Attendance',
            res_model: 'attendance.record',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: [['timestamp', '>=', dateStr + ' 00:00:00'], ['timestamp', '<', dateStr + ' 23:59:59']],
            target: 'current',
        });
    }

    openWeekAttendance() {
        const today = new Date();
        const weekStart = new Date(today);
        weekStart.setDate(today.getDate() - today.getDay());
        const dateStr = weekStart.toISOString().split('T')[0];
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'This Week Attendance',
            res_model: 'attendance.record',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: [['timestamp', '>=', dateStr + ' 00:00:00']],
            target: 'current',
        });
    }

    openPendingProcessing() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Pending Processing',
            res_model: 'attendance.record',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: [['attendance_process_id', '=', false], ['mapped_employee_id', '!=', false], ['is_duplicate', '=', false]],
            target: 'current',
        });
    }

    openPendingCommands() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Pending Commands',
            res_model: 'device.command',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: [['status', '=', 'sent']],
            target: 'current',
        });
    }

    openFailedCommands() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Failed Commands',
            res_model: 'device.command',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: [['status', 'in', ['failed', 'timeout']]],
            target: 'current',
        });
    }

    openUnmappedUsers() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Unmapped Users',
            res_model: 'device.user',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: [['employee_id', '=', false]],
            target: 'current',
        });
    }

    openAllUsers() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Device Users',
            res_model: 'device.user',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            target: 'current',
        });
    }

    openAttendanceRecord(recordId) {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Attendance Record',
            res_model: 'attendance.record',
            res_id: recordId,
            view_mode: 'form',
            views: [[false, 'form']],
            target: 'current',
        });
    }

    openDevice(deviceId) {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Device',
            res_model: 'attendance.device',
            res_id: deviceId,
            view_mode: 'form',
            views: [[false, 'form']],
            target: 'current',
        });
    }

    openCommand(commandId) {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Command',
            res_model: 'device.command',
            res_id: commandId,
            view_mode: 'form',
            views: [[false, 'form']],
            target: 'current',
        });
    }

    getStatusBadgeClass(status) {
        const statusClasses = {
            'online': 'bg-success',
            'warning': 'bg-warning text-dark',
            'offline': 'bg-danger',
            'sent': 'bg-info',
            'received': 'bg-success',
            'failed': 'bg-danger',
            'timeout': 'bg-warning text-dark',
            'cancelled': 'bg-secondary',
            'check_in': 'bg-success',
            'check_out': 'bg-primary',
            'repeated': 'bg-secondary',
        };
        return statusClasses[status] || 'bg-secondary';
    }
}

registry.category("actions").add("attendance_dashboard", AttendanceDashboard);
