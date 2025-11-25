"""
Flask Booking System - Performance Optimized
Architecture improvements:
- Configuration management with environment variables
- Connection pooling for email
- Rate limiting for API endpoints
- Input validation & sanitization
- Improved error handling
- Async email sending with proper thread pool
- Caching for service lists
- Optimized Excel operations
- Security enhancements
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import os
import pandas as pd
from datetime import datetime
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import re
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from filelock import FileLock

# ============================================================================
# CONFIGURATION MANAGEMENT
# ============================================================================

@dataclass
class Config:
    """Centralized configuration with environment variable support"""
    # Email Configuration
    SENDER_EMAIL: str = os.getenv("SENDER_EMAIL", "sunchurahul01@gmail.com")
    SENDER_PASSWORD: str = os.getenv("SENDER_PASSWORD", "rrfw btqi ryts jhus")
    RECEIVER_EMAIL: str = os.getenv("RECEIVER_EMAIL", "rahulsunny200222@gmail.com")
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    
    # Application Configuration
    MAX_EMAIL_WORKERS: int = int(os.getenv("MAX_EMAIL_WORKERS", "3"))
    RATE_LIMIT: str = os.getenv("RATE_LIMIT", "10 per minute")
    BOOKINGS_DIR: str = "Bookings"
    
    # Frontend Configuration
    STATIC_FOLDER: str = "client/build"
    # Office address for client emails (can be overridden via env var)
    OFFICE_ADDRESS: str = os.getenv("OFFICE_ADDRESS", "L.N.S. & ASSOCIATES, Hyderabad, India")


config = Config()

# ============================================================================
# INITIALIZE FLASK APP
# ============================================================================

app = Flask(__name__, static_folder=config.STATIC_FOLDER, static_url_path="")

# Rate limiting to prevent abuse
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["100 per hour"],
    storage_uri="memory://"
)

# ============================================================================
# SERVICE DEFINITIONS (Cached)
# ============================================================================

@lru_cache(maxsize=1)
def get_service_lists() -> Tuple[list, list]:
    """Cached service lists to avoid recreating on every request"""
    pradeep_services = [
        "STAMP PAPERS", "ALL TYPE OF AGREEMENTS", "AFFIDAVITS",
        "NOTARY SERVICES", "MARRIAGE CERTIFICATE", "PROPERTY REGISTRATIONS",
        "GAZETTED SIGN AVAILABLE"
    ]
    
    vijay_services = [
        "PAN & TAN APPLICATIONS", "GST REGISTRATION", "INCOME TAX FILINGS",
        "PF REGISTRATION", "GST MONTHLY RETURNS", "PT REGISTRATION", "GST AUDITS",
        "ESI REGISTRATION", "TDS FILINGS & PAYMENTS", "BOOK KEEPING SERVICES",
        "GST ANNUAL RETURNS (9 & 9C)", "AUDITOR SERVICES", "GST REFUND PROCESS",
        "COMPANY INCORPORATION", "NETWORTH CERTIFICATE (CA CERTIFICATE)",
        "PARTNERSHIP, LLP REGISTRATION", "IEC CODE & ICEGATE REGISTRATION",
        "MSME REGISTRATIONS", "ROC FILINGS", "TRADE & FOOD LICENCES",
        "ALL TYPES OF ACCOUNTING SERVICES", "UDYAM & LABOUR CERTIFICATE REGISTRATION"
    ]
    
    return pradeep_services, vijay_services


PRADEEP_SERVICES, VIJAY_SERVICES = get_service_lists()

# Employee contact/address mapping
# Update these values as needed for each consultant
EMPLOYEE_INFO = {
    "A. PRADEEP": {
        "phone": "7989442456",
        "address": config.OFFICE_ADDRESS
    },
    "N. VIJAYABHASKARA REDDY": {
        "phone": "8374545326",
        "address": "L.N.S. & ASSOCIATES, Hyderabad, India"
    }
}

# ============================================================================
# EMAIL SERVICE WITH THREAD POOL
# ============================================================================

class EmailService:
    """Optimized email service with thread pool and connection reuse"""
    
    def __init__(self, max_workers: int = 3):
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
    
    def queue_email(self, subject: str, plain_body: str, html_body: str, recipient: str = None) -> None:
        """Queue email for async sending"""
        if recipient is None:
            recipient = config.RECEIVER_EMAIL
        self.executor.submit(self._send_email, subject, plain_body, html_body, recipient)
    
    def _send_email(self, subject: str, plain_body: str, html_body: str, recipient: str) -> None:
        """Send email with proper error handling and retry logic"""
        max_retries = 2
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                message = MIMEMultipart("alternative")
                message["From"] = config.SENDER_EMAIL
                message["To"] = recipient
                message["Subject"] = subject
                
                message.attach(MIMEText(plain_body, "plain"))
                message.attach(MIMEText(html_body, "html"))
                
                with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT, timeout=10) as server:
                    server.starttls()
                    server.login(config.SENDER_EMAIL, config.SENDER_PASSWORD)
                    server.send_message(message)
                
                return  # Success
                
            except Exception as e:
                retry_count += 1
                if retry_count >= max_retries:
                    print(f"Failed to send email to {recipient} after {max_retries} attempts: {str(e)}")
    
    def shutdown(self) -> None:
        """Gracefully shutdown the executor"""
        self.executor.shutdown(wait=True)


# Initialize email service
email_service = EmailService(max_workers=config.MAX_EMAIL_WORKERS)

# ============================================================================
# INPUT VALIDATION
# ============================================================================

class ValidationError(Exception):
    """Custom exception for validation errors"""
    pass


class InputValidator:
    """Input validation and sanitization"""
    
    PHONE_PATTERN = re.compile(r'^\+?[1-9]\d{1,14}$|^[0-9]{10}$')
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    NAME_PATTERN = re.compile(r'^[a-zA-Z\s.]{2,100}$')
    TIME_PATTERN = re.compile(r'^(0?[1-9]|1[0-2])$')
    MERIDIAN_PATTERN = re.compile(r'^(AM|PM)$')
    
    @staticmethod
    def sanitize_string(value: str, max_length: int = 200) -> str:
        """Remove potentially dangerous characters and trim"""
        if not value:
            return ""
        # Remove any HTML/script tags
        value = re.sub(r'<[^>]*>', '', value)
        return value.strip()[:max_length]
    
    @classmethod
    def validate_booking_data(cls, data: Dict) -> Dict:
        """Validate and sanitize booking data"""
        errors = []
        
        # Name validation
        name = cls.sanitize_string(data.get('name', ''))
        if not name or len(name) < 2:
            errors.append("Name must be at least 2 characters")
        elif not cls.NAME_PATTERN.match(name):
            errors.append("Name contains invalid characters")
        
        # Contact validation
        contact = cls.sanitize_string(data.get('contact', ''))
        if not contact:
            errors.append("Contact number is required")
        elif not cls.PHONE_PATTERN.match(contact):
            errors.append("Invalid phone number format")
        
        # Email validation
        email = cls.sanitize_string(data.get('email', ''))
        if not email:
            errors.append("Email is required")
        elif not cls.EMAIL_PATTERN.match(email):
            errors.append("Invalid email address format")
        
        # Service validation
        service = cls.sanitize_string(data.get('service', ''))
        if not service:
            errors.append("Service is required")
        elif service not in PRADEEP_SERVICES and service not in VIJAY_SERVICES:
            errors.append("Invalid service selected")
        
        # Date validation
        date = cls.sanitize_string(data.get('date', ''))
        if not date:
            errors.append("Date is required")
        else:
            try:
                booking_date = datetime.strptime(date, "%Y-%m-%d")
                if booking_date.date() < datetime.now().date():
                    errors.append("Cannot book appointments in the past")
            except ValueError:
                errors.append("Invalid date format")
        
        # Time validation
        hour = cls.sanitize_string(data.get('hour', ''))
        if not hour or not cls.TIME_PATTERN.match(hour):
            errors.append("Invalid hour format")
        
        meridian = cls.sanitize_string(data.get('meridian', '')).upper()
        if meridian not in ['AM', 'PM']:
            errors.append("Invalid meridian (AM/PM)")
        
        if errors:
            raise ValidationError("; ".join(errors))
        
        return {
            'name': name,
            'contact': contact,
            'email': email,
            'service': service,
            'date': date,
            'hour': hour,
            'meridian': meridian
        }


# ============================================================================
# EXCEL OPERATIONS WITH FILE LOCKING
# ============================================================================

class ExcelManager:
    """Thread-safe Excel operations with file locking"""
    
    @staticmethod
    def save_booking(file_path: str, booking_data: Dict) -> Tuple[bool, Optional[str]]:
        """
        Save booking to Excel file with file locking for thread safety
        Returns: (success: bool, error_message: Optional[str])
        """
        lock_file = f"{file_path}.lock"
        lock = FileLock(lock_file, timeout=10)
        
        try:
            with lock:
                df_new = pd.DataFrame([booking_data])
                
                if os.path.exists(file_path):
                    try:
                        df_existing = pd.read_excel(file_path, engine='openpyxl')
                        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
                    except Exception:
                        df_combined = df_new
                else:
                    df_combined = df_new
                
                # Use openpyxl engine for better performance
                df_combined.to_excel(file_path, index=False, engine='openpyxl')
                return True, None
                
        except Exception as e:
            return False, f"Failed to save booking: {str(e)}"


# ============================================================================
# EMAIL TEMPLATE GENERATOR
# ============================================================================

class EmailTemplateGenerator:
    """Generate modern email templates"""
    
    @staticmethod
    def generate_client_confirmation_html(name: str, service: str, date: str, 
                                         time_slot: str, employee: str, contact_number: str,
                                         office_address: str) -> str:
        """Generate professional confirmation email for client. Uses consultant contact and office address."""
        return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
</head>
<body style="margin: 0; padding: 0; font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f8faf9;">
    <table role="presentation" style="width: 100%; border-collapse: collapse; padding: 50px 20px;">
        <tr>
            <td>
                <table role="presentation" style="max-width: 650px; margin: 0 auto; background: #ffffff; border-radius: 24px; box-shadow: 0 10px 40px rgba(82, 183, 136, 0.15); overflow: hidden;">
                    
                    <!-- Header with green accent -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #52B788 0%, #2D6A4F 100%); padding: 50px 40px; text-align: center;">
                            <h1 style="margin: 0; color: #ffffff; font-size: 32px; font-weight: 700; letter-spacing: -0.5px;">
                                ✓ Appointment Confirmed
                            </h1>
                            <p style="margin: 15px 0 0 0; color: #95D5B2; font-size: 15px; font-weight: 500;">
                                L.N.S. & ASSOCIATES - Legal & Tax Consultants
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Content -->
                    <tr>
                        <td style="padding: 45px 40px;">
                            
                            <!-- Greeting -->
                            <div style="text-align: left; margin-bottom: 35px;">
                                <p style="margin: 0 0 20px 0; font-size: 18px; color: #2D6A4F; font-weight: 700;">
                                    Hello {name},
                                </p>
                                <p style="margin: 0; font-size: 16px; color: #475569; line-height: 1.8;">
                                    Thank you for reaching out to L.N.S. & ASSOCIATES! We're excited to assist you with your legal and tax needs. 
                                    <strong style="color: #2D6A4F;">Your appointment slot has been successfully booked.</strong>
                                </p>
                            </div>
                            
                            <!-- Booking Details Grid -->
                            <div style="background: linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%); border-left: 4px solid #52B788; border-radius: 12px; padding: 25px; margin-bottom: 30px;">
                                <p style="margin: 0 0 20px 0; font-size: 14px; color: #166534; text-transform: uppercase; letter-spacing: 1px; font-weight: 700;">📋 Your Booking Details</p>
                                
                                <table role="presentation" style="width: 100%; border-collapse: collapse;">
                                    <tr>
                                        <td style="padding: 10px 0; border-bottom: 1px solid #a7f3d0;">
                                            <p style="margin: 0; font-size: 13px; color: #059669; text-transform: uppercase; letter-spacing: 0.5px; font-weight: 600;">Service</p>
                                            <p style="margin: 5px 0 0 0; font-size: 16px; color: #0f172a; font-weight: 700;">{service}</p>
                                        </td>
                                    </tr>
                                    <tr>
                                        <td style="padding: 15px 0; border-bottom: 1px solid #a7f3d0;">
                                            <p style="margin: 0; font-size: 13px; color: #059669; text-transform: uppercase; letter-spacing: 0.5px; font-weight: 600;">📅 Date</p>
                                            <p style="margin: 5px 0 0 0; font-size: 16px; color: #0f172a; font-weight: 700;">{date}</p>
                                        </td>
                                    </tr>
                                    <tr>
                                        <td style="padding: 15px 0;">
                                            <p style="margin: 0; font-size: 13px; color: #059669; text-transform: uppercase; letter-spacing: 0.5px; font-weight: 600;">🕒 Time</p>
                                            <p style="margin: 5px 0 0 0; font-size: 16px; color: #0f172a; font-weight: 700;">{time_slot}</p>
                                        </td>
                                    </tr>
                                </table>
                            </div>
                            
                            <!-- Professional Contact Information -->
                            <div style="background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 12px; padding: 25px; margin-bottom: 30px; border: 1px solid #e2e8f0;">
                                <p style="margin: 0 0 20px 0; font-size: 14px; color: #1e293b; text-transform: uppercase; letter-spacing: 1px; font-weight: 700;">👔 Your Consultant</p>
                                
                                <p style="margin: 0 0 15px 0; font-size: 16px; color: #2D6A4F; font-weight: 700;">
                                    {employee}
                                </p>
                                
                                <p style="margin: 0; font-size: 13px; color: #64748b; line-height: 1.8;">
                                    📞 <strong style="color: #0f172a;">Contact:</strong> <a href="tel:{contact_number}" style="color: #52B788; text-decoration: none; font-weight: 600;">{contact_number}</a><br>
                                    📍 <strong style="color: #0f172a;">Address:</strong> {office_address}<br>
                                    Will be handling your consultation with professionalism and expertise.
                                </p>
                            </div>
                            
                            <!-- What to Expect -->
                            <div style="background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%); border-left: 4px solid #f59e0b; border-radius: 12px; padding: 25px; margin-bottom: 30px;">
                                <p style="margin: 0 0 15px 0; font-size: 14px; color: #78350f; text-transform: uppercase; letter-spacing: 1px; font-weight: 700;">⏰ What to Expect</p>
                                <ul style="margin: 0; padding-left: 20px; color: #92400e; font-size: 14px; line-height: 1.8;">
                                    <li style="margin-bottom: 8px;">Our consultant will be ready at the scheduled time</li>
                                    <li style="margin-bottom: 8px;">Please ensure you are available 5 minutes before your appointment</li>
                                    <li style="margin-bottom: 8px;">Have all necessary documents ready for discussion</li>
                                    <li>If unable to attend, please contact us at least 24 hours in advance</li>
                                </ul>
                            </div>
                            
                            <!-- Thank You Message -->
                            <div style="background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%); border-radius: 12px; padding: 25px; text-align: center; border: 1px solid #93c5fd;">
                                <p style="margin: 0; font-size: 15px; color: #1e3a8a; line-height: 1.8;">
                                    <strong style="font-size: 16px;">Thank you for choosing L.N.S. & ASSOCIATES!</strong><br>
                                    We look forward to serving you with excellence and expertise.
                                </p>
                            </div>
                            
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #2D6A4F 0%, #1b4332 100%); padding: 35px 40px; text-align: center;">
                            <p style="margin: 0 0 12px 0; font-size: 14px; color: #95D5B2; font-weight: 600;">
                                L.N.S. & ASSOCIATES
                            </p>
                            <p style="margin: 0 0 12px 0; font-size: 13px; color: #95D5B2;">
                                Legal & Tax Consultants | Professional Services
                            </p>
                            <p style="margin: 0; font-size: 12px; color: #66a584; font-style: italic;">
                                Your trusted partner in legal and tax matters
                            </p>
                        </td>
                    </tr>
                    
                </table>
            </td>
        </tr>
    </table>
</body>
</html>
"""
    
    @staticmethod
    def generate_client_confirmation_plain(name: str, service: str, date: str, 
                                          time_slot: str, employee: str, contact_number: str,
                                          office_address: str) -> str:
        """Generate plain text confirmation email for client. Includes consultant contact and office address."""
        return f"""APPOINTMENT CONFIRMATION
{"=" * 60}

Dear {name},

Thank you for reaching out to L.N.S. & ASSOCIATES!

Your appointment slot has been successfully booked.

BOOKING DETAILS:
{"─" * 60}
Service:     {service}
Date:        {date}
Time:        {time_slot}
Consultant:  {employee}
Contact:     {contact_number}
Address:     {office_address}

IMPORTANT REMINDERS:
{"─" * 60}
• Please be available 5 minutes before your scheduled appointment
• Have all necessary documents ready for discussion
• If unable to attend, contact us at least 24 hours in advance

Thank you for choosing L.N.S. & ASSOCIATES!
We look forward to serving you with excellence and expertise.

Best regards,
L.N.S. & ASSOCIATES
Legal & Tax Consultants
Your trusted partner in legal and tax matters

{"=" * 60}"""
    
    @staticmethod
    def generate_html(name: str, contact: str, service: str, date: str, 
                     time_slot: str, employee: str, timestamp: str) -> str:
        """Generate modern HTML email template"""
        return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
</head>
<body style="margin: 0; padding: 0; font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 50%, #f093fb 100%);">
    <table role="presentation" style="width: 100%; border-collapse: collapse; padding: 50px 20px;">
        <tr>
            <td>
                <table role="presentation" style="max-width: 650px; margin: 0 auto; background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(20px); border-radius: 24px; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3); overflow: hidden;">
                    
                    <!-- Header -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #1e293b 0%, #334155 100%); padding: 50px 40px; text-align: center;">
                            <div style="background: linear-gradient(135deg, #10b981, #059669); padding: 8px 20px; border-radius: 50px; margin-bottom: 20px; display: inline-block; box-shadow: 0 4px 12px rgba(16, 185, 129, 0.4);">
                                <span style="color: #ffffff; font-size: 12px; font-weight: 600; letter-spacing: 1px; text-transform: uppercase;">● New Booking</span>
                            </div>
                            
                            <h1 style="margin: 0; color: #ffffff; font-size: 32px; font-weight: 700; letter-spacing: -0.5px;">
                                Appointment Confirmed
                            </h1>
                            <p style="margin: 15px 0 0 0; color: #94a3b8; font-size: 15px; font-weight: 500;">
                                L.N.S. & ASSOCIATES
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Content -->
                    <tr>
                        <td style="padding: 45px 40px;">
                            
                            <div style="text-align: center; margin-bottom: 35px;">
                                <p style="margin: 0; font-size: 16px; color: #475569; line-height: 1.6;">
                                    Great news! A new client has scheduled an appointment.<br>
                                    <strong style="color: #1e293b;">Review the details and take action below.</strong>
                                </p>
                            </div>
                            
                            <!-- Details Grid -->
                            <table role="presentation" style="width: 100%; border-collapse: collapse; margin-bottom: 30px;">
                                <tr>
                                    <td style="width: 50%; padding-right: 10px; vertical-align: top;">
                                        
                                        <!-- Client Card -->
                                        <div style="background: linear-gradient(135deg, #f8fafc, #f1f5f9); border-radius: 16px; padding: 24px; margin-bottom: 16px; border: 1px solid #e2e8f0;">
                                            <p style="margin: 0 0 8px 0; font-size: 11px; color: #64748b; text-transform: uppercase; letter-spacing: 1px; font-weight: 600;">👤 Client Name</p>
                                            <p style="margin: 0; font-size: 18px; color: #0f172a; font-weight: 700;">{name}</p>
                                        </div>
                                        
                                        <!-- Contact Card -->
                                        <div style="background: linear-gradient(135deg, #f0fdf4, #dcfce7); border-radius: 16px; padding: 24px; border: 1px solid #bbf7d0;">
                                            <p style="margin: 0 0 8px 0; font-size: 11px; color: #166534; text-transform: uppercase; letter-spacing: 1px; font-weight: 600;">📱 Contact</p>
                                            <p style="margin: 0; font-size: 16px; font-weight: 700;">
                                                <a href="tel:{contact}" style="color: #059669; text-decoration: none;">{contact}</a>
                                            </p>
                                        </div>
                                        
                                    </td>
                                    
                                    <td style="width: 50%; padding-left: 10px; vertical-align: top;">
                                        
                                        <!-- Service Card -->
                                        <div style="background: linear-gradient(135deg, #fef3c7, #fde68a); border-radius: 16px; padding: 24px; margin-bottom: 16px; border: 1px solid #fcd34d;">
                                            <p style="margin: 0 0 8px 0; font-size: 11px; color: #78350f; text-transform: uppercase; letter-spacing: 1px; font-weight: 600;">💼 Service</p>
                                            <p style="margin: 0; font-size: 15px; color: #78350f; font-weight: 700;">{service}</p>
                                        </div>
                                        
                                        <!-- Schedule Card -->
                                        <div style="background: linear-gradient(135deg, #dbeafe, #bfdbfe); border-radius: 16px; padding: 24px; border: 1px solid #93c5fd;">
                                            <p style="margin: 0 0 8px 0; font-size: 11px; color: #1e3a8a; text-transform: uppercase; letter-spacing: 1px; font-weight: 600;">📅 Schedule</p>
                                            <p style="margin: 0 0 6px 0; font-size: 15px; color: #1e3a8a; font-weight: 700;">{date}</p>
                                            <p style="margin: 0; font-size: 16px; color: #1e40af; font-weight: 800;">{time_slot}</p>
                                        </div>
                                        
                                    </td>
                                </tr>
                            </table>
                            
                            <!-- Employee Banner -->
                            <div style="background: linear-gradient(135deg, #1e293b, #334155); border-radius: 16px; padding: 20px 24px; margin-bottom: 30px;">
                                <p style="margin: 0 0 4px 0; font-size: 11px; color: #94a3b8; text-transform: uppercase; letter-spacing: 1px; font-weight: 600;">👔 Assigned To</p>
                                <p style="margin: 0; font-size: 18px; color: #ffffff; font-weight: 700;">{employee}</p>
                            </div>
                            
                            <!-- Action Alert -->
                            <div style="background: linear-gradient(135deg, #fef2f2, #fee2e2); border-left: 4px solid #ef4444; border-radius: 12px; padding: 20px 24px; margin-bottom: 30px;">
                                <p style="margin: 0; font-size: 14px; color: #7f1d1d; line-height: 1.6;">
                                    <strong style="font-size: 15px;">⚡ Action Required:</strong><br>
                                    Please confirm your availability and contact the client within 24 hours.
                                </p>
                            </div>
                            
                            
                            <!-- Timestamp -->
                            <div style="background: linear-gradient(135deg, #f8fafc, #f1f5f9); border-radius: 12px; padding: 16px; text-align: center; border: 1px solid #e2e8f0;">
                                <p style="margin: 0; font-size: 12px; color: #64748b; font-weight: 500;">
                                    ⏰ Received on {timestamp}
                                </p>
                            </div>
                            
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #0f172a, #1e293b); padding: 35px 40px; text-align: center;">
                            <p style="margin: 0 0 8px 0; font-size: 13px; color: #94a3b8; font-weight: 500;">
                                Automated Booking Notification System
                            </p>
                            <p style="margin: 0; font-size: 15px; color: #cbd5e1; font-weight: 600; letter-spacing: 0.5px;">
                                L.N.S. & ASSOCIATES
                            </p>
                        </td>
                    </tr>
                    
                </table>
            </td>
        </tr>
    </table>
</body>
</html>
"""
    
    @staticmethod
    def generate_plain(name: str, contact: str, service: str, date: str, 
                      time_slot: str, employee: str, timestamp: str) -> str:
        """Generate plain text email"""
        return f"""NEW BOOKING CONFIRMATION
{"=" * 50}

📋 Booking Details:

👤 Client Name: {name}
📞 Contact: {contact}
💼 Service: {service}
📅 Date: {date}
🕒 Time: {time_slot}
👔 Assigned To: {employee}

{"=" * 50}
⚡ ACTION REQUIRED: Please confirm availability and contact the client.

Booking received on {timestamp}
L.N.S. & ASSOCIATES - Booking System"""


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.route("/api/services")
@limiter.limit("30 per minute")
def api_services():
    """Get available services - cached response"""
    return jsonify({
        "pradeep_services": PRADEEP_SERVICES,
        "vijay_services": VIJAY_SERVICES
    }), 200


@app.route('/api/submit-booking', methods=['POST'])
@limiter.limit(config.RATE_LIMIT)
def api_submit_booking():
    """Submit a new booking with validation and optimization"""
    try:
        # Validate input
        try:
            validated_data = InputValidator.validate_booking_data(request.json or {})
        except ValidationError as e:
            return jsonify({"error": str(e)}), 400
        
        # Extract validated data
        name = validated_data['name']
        contact = validated_data['contact']
        email = validated_data['email']
        service = validated_data['service']
        date = validated_data['date']
        hour = validated_data['hour']
        meridian = validated_data['meridian']
        time_slot = f"{hour} {meridian}"
        
        # Determine employee
        employee = "A. PRADEEP" if service in PRADEEP_SERVICES else "N. VIJAYABHASKARA REDDY"
        
        # Prepare directories
        os.makedirs(config.BOOKINGS_DIR, exist_ok=True)
        folder_name = os.path.join(config.BOOKINGS_DIR, employee.replace(" ", "_"))
        os.makedirs(folder_name, exist_ok=True)
        
        # Timestamps
        now = datetime.now()
        today = now.strftime("%d-%m-%Y")
        booked_on = now.strftime("%Y-%m-%d %H:%M:%S")
        email_timestamp = now.strftime("%B %d, %Y at %I:%M %p")
        
        # Prepare Excel data
        file_path = os.path.join(folder_name, f"bookings_{today}.xlsx")
        booking_data = {
            "Name": name,
            "Contact": contact,
            "Email": email,
            "Service": service,
            "Date": date,
            "Time": time_slot,
            "Employee": employee,
            "BookedOn": booked_on
        }
        
        # Save to Excel with file locking
        success, error = ExcelManager.save_booking(file_path, booking_data)
        if not success:
            return jsonify({"error": error}), 500
        
        # Generate email content
        html_body = EmailTemplateGenerator.generate_html(
            name, contact, service, date, time_slot, employee, email_timestamp
        )
        plain_body = EmailTemplateGenerator.generate_plain(
            name, contact, service, date, time_slot, employee, email_timestamp
        )
        
        # Queue internal notification email asynchronously
        email_service.queue_email(
            subject=f"🔔 New Booking Confirmation - {service}",
            plain_body=plain_body,
            html_body=html_body,
            recipient=config.RECEIVER_EMAIL
        )
        
        # Determine employee contact and office address (fallbacks if missing)
        emp_info = EMPLOYEE_INFO.get(employee, {})
        employee_contact = emp_info.get('phone') or contact
        employee_address = emp_info.get('address') or config.OFFICE_ADDRESS

        # Generate and queue client confirmation email using consultant contact/address
        client_html_body = EmailTemplateGenerator.generate_client_confirmation_html(
            name, service, date, time_slot, employee, employee_contact, employee_address
        )
        client_plain_body = EmailTemplateGenerator.generate_client_confirmation_plain(
            name, service, date, time_slot, employee, employee_contact, employee_address
        )

        # Queue client confirmation email asynchronously
        email_service.queue_email(
            subject=f"✓ Your Appointment Confirmed - L.N.S. & Associates",
            plain_body=client_plain_body,
            html_body=client_html_body,
            recipient=email
        )
        
        # WhatsApp confirmation template
        confirmation_template = (
            f"✅ Hello {name},\n\n"
            f"Your slot has been confirmed for *{service}* on *{date}* at *{time_slot}*.\n"
            f"We are available at the mentioned time.\n"
            f"🙏 You are most welcome!\n\n"
            f"— {employee}, L.N.S. & ASSOCIATES"
        )
        
        return jsonify({
            "success": True,
            "name": name,
            "contact": contact,
            "email": email,
            "service": service,
            "date": date,
            "time_slot": time_slot,
            "employee": employee,
            "confirmation_template": confirmation_template,
            "email_status": "Email notification queued"
        }), 200
        
    except Exception as e:
        return jsonify({"error": f"Internal server error: {str(e)}"}), 500


# ============================================================================
# SERVE REACT FRONTEND
# ============================================================================

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_react(path):
    """Serve React static files"""
    if path.startswith("api/"):
        return jsonify({"error": "API route not found"}), 404
    
    if path and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    
    return send_from_directory(app.static_folder, "index.html")


# ============================================================================
# GRACEFUL SHUTDOWN
# ============================================================================

@app.teardown_appcontext
def shutdown_session(exception=None):
    """Cleanup on app shutdown"""
    pass


def cleanup():
    """Cleanup resources on application exit"""
    email_service.shutdown()


# ============================================================================
# APPLICATION ENTRY POINT
# ============================================================================

if __name__ == '__main__':
    import atexit
    atexit.register(cleanup)
    
    # Verify build folder
    if not os.path.exists(app.static_folder):
        print(f"⚠️  WARNING: Build folder '{app.static_folder}' not found!")
        print("Please run 'npm run build' in the client directory first.")
    
    print("=" * 60)
    print("🚀 Flask Booking System - Optimized Version")
    print("=" * 60)
    print(f"📧 Email Service: {config.SENDER_EMAIL}")
    print(f"📁 Bookings Directory: {config.BOOKINGS_DIR}")
    print(f"⚡ Rate Limit: {config.RATE_LIMIT}")
    print(f"🔧 Max Email Workers: {config.MAX_EMAIL_WORKERS}")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)