from django.urls import path

from .report_views import (
    AttendanceExportView,
    AttendanceReportView,
    DepartmentReportView,
    EmployeeExportView,
    EmployeeReportView,
    LeaveReportView,
    MonthlyAttendanceReportView,
)

urlpatterns = [
    path('employees/', EmployeeReportView.as_view(), name='report-employees'),
    path('departments/', DepartmentReportView.as_view(), name='report-departments'),
    path('attendance/', AttendanceReportView.as_view(), name='report-attendance'),
    path('attendance/monthly/', MonthlyAttendanceReportView.as_view(), name='report-attendance-monthly'),
    path('leaves/', LeaveReportView.as_view(), name='report-leaves'),
    path('export/employees/', EmployeeExportView.as_view(), name='export-employees'),
    path('export/attendance/', AttendanceExportView.as_view(), name='export-attendance'),
]
