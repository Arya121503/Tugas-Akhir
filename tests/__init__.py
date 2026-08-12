"""
Tests Package
=============

Test suite untuk aplikasi Telkom Property Rental System.

Struktur:
---------
- test_critical_bugs.py  : Test untuk bug-bug kritis yang sudah diperbaiki
- test_features.py       : Test untuk fitur-fitur aplikasi
- test_integration.py    : Test integrasi end-to-end (TBD)
- test_performance.py    : Test performa (TBD)

Usage:
------
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_critical_bugs.py -v

# Run specific test class
pytest tests/test_features.py::TestAuthentication -v

# Run specific test
pytest tests/test_features.py::TestAuthentication::test_login_success -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html
"""

__version__ = '1.0.0'
