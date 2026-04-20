/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onMounted, onWillUnmount } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class AttendanceRecheckProgress extends Component {
    static template = "an_push_attendance.RecheckProgress";
    static props = ["*"];

    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.busService = useService("bus_service");
        this._pollTimer = null;

        this.state = useState({
            progress: 0,
            current_employee: "",
            processed: 0,
            total: this.props.action?.params?.total || 0,
            records: 0,
            status: "processing",
            errors: [],
        });

        // Subscribe to bus notifications for real-time updates
        this._onProgress = this._onProgress.bind(this);
        this.busService.subscribe("attendance_recheck_progress", this._onProgress);

        // Also poll wizard record as fallback (handles race condition)
        onMounted(() => {
            this._startPolling();
        });

        onWillUnmount(() => {
            this.busService.unsubscribe("attendance_recheck_progress", this._onProgress);
            this._stopPolling();
        });
    }

    _startPolling() {
        this._poll();
        this._pollTimer = setInterval(() => this._poll(), 2000);
    }

    _stopPolling() {
        if (this._pollTimer) {
            clearInterval(this._pollTimer);
            this._pollTimer = null;
        }
    }

    async _poll() {
        const wizardId = this.props.action?.params?.wizard_id;
        if (!wizardId) return;

        try {
            const records = await this.orm.read(
                "attendance.recheck.wizard",
                [wizardId],
                ["state", "processed_employees", "total_employees", "current_employee_name", "total_records", "errors_text"]
            );
            if (!records || !records.length) {
                // Wizard record was cleaned up - stop polling
                this._stopPolling();
                if (this.state.status === "processing") {
                    this.state.status = "done";
                }
                return;
            }
            const data = records[0];
            const total = data.total_employees || this.state.total;
            const processed = data.processed_employees || 0;

            this.state.processed = processed;
            this.state.total = total;
            this.state.current_employee = data.current_employee_name || "";
            this.state.records = data.total_records || 0;
            this.state.progress = total > 0 ? Math.round(processed / total * 100 * 10) / 10 : 0;

            if (data.state === "done" || data.state === "error") {
                this.state.status = data.state;
                if (data.errors_text) {
                    this.state.errors = data.errors_text.split("\n");
                }
                this._stopPolling();
            }
        } catch (e) {
            // Wizard may have been deleted (transient cleanup)
            console.warn("Polling error:", e);
        }
    }

    _onProgress(payload) {
        // Only handle notifications for our wizard
        const wizardId = this.props.action?.params?.wizard_id;
        if (wizardId && payload.wizard_id !== wizardId) {
            return;
        }
        this.state.progress = payload.progress || 0;
        this.state.current_employee = payload.current || "";
        this.state.processed = payload.processed || 0;
        this.state.total = payload.total || this.state.total;
        this.state.records = payload.records || 0;
        this.state.status = payload.status || "processing";
        if (payload.errors && payload.errors.length) {
            this.state.errors = payload.errors;
        }
        // Stop polling if done via bus
        if (payload.status === "done" || payload.status === "error") {
            this._stopPolling();
        }
    }

    get progressWidth() {
        return `width: ${this.state.progress}%`;
    }

    get progressText() {
        return `${Math.round(this.state.progress)}%`;
    }

    get isDone() {
        return this.state.status === "done";
    }

    get isError() {
        return this.state.status === "error";
    }

    get isProcessing() {
        return this.state.status === "processing";
    }

    get hasErrors() {
        return this.state.errors.length > 0;
    }

    onClose() {
        this.action.doAction("an_push_attendance.action_attendance_dashboard", {
            clearBreadcrumbs: true,
        });
    }
}

registry.category("actions").add("attendance_recheck_progress", AttendanceRecheckProgress);
