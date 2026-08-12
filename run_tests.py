"""
Test Runner Script
===================

Script untuk menjalankan semua test dan menghasilkan laporan.

Usage:
------
python run_tests.py                    # Run all tests
python run_tests.py --critical-only    # Run critical bug tests only
python run_tests.py --features-only    # Run feature tests only
python run_tests.py --with-coverage    # Run with coverage report
python run_tests.py --quick            # Run quick tests only (skip slow tests)
"""

import sys
import subprocess
import argparse
from pathlib import Path
from datetime import datetime


def run_command(cmd):
    """Run shell command and return result"""
    print(f"\n{'='*80}")
    print(f"Running: {' '.join(cmd)}")
    print(f"{'='*80}\n")
    
    result = subprocess.run(cmd, capture_output=False)
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(description='Run test suite')
    parser.add_argument('--critical-only', action='store_true', 
                       help='Run only critical bug tests')
    parser.add_argument('--features-only', action='store_true',
                       help='Run only feature tests')
    parser.add_argument('--with-coverage', action='store_true',
                       help='Generate coverage report')
    parser.add_argument('--quick', action='store_true',
                       help='Run quick tests only')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Verbose output')
    
    args = parser.parse_args()
    
    # Check if pytest is installed
    try:
        subprocess.run(['pytest', '--version'], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("ERROR: pytest not installed!")
        print("Install test dependencies with: pip install -r requirements-test.txt")
        sys.exit(1)
    
    # Build test command
    cmd = ['pytest']
    
    # Add test file selection
    if args.critical_only:
        cmd.append('tests/test_critical_bugs.py')
    elif args.features_only:
        cmd.append('tests/test_features.py')
    else:
        cmd.append('tests/')
    
    # Add options
    if args.verbose:
        cmd.append('-v')
    else:
        cmd.append('-v')  # Always verbose for better output
    
    # Coverage options
    if args.with_coverage:
        cmd.extend([
            '--cov=app',
            '--cov-report=html',
            '--cov-report=term-missing'
        ])
    
    # Quick tests
    if args.quick:
        cmd.extend(['-m', 'not slow'])
    
    # Additional useful options
    cmd.extend([
        '--tb=short',  # Shorter traceback format
        '--maxfail=5',  # Stop after 5 failures
        '--color=yes'   # Colored output
    ])
    
    # Run tests
    print(f"\n{'#'*80}")
    print(f"# TELKOM PROPERTY RENTAL - TEST SUITE")
    print(f"# Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'#'*80}\n")
    
    success = run_command(cmd)
    
    # Print summary
    print(f"\n{'#'*80}")
    if success:
        print("# ✅ ALL TESTS PASSED!")
    else:
        print("# ❌ SOME TESTS FAILED!")
    print(f"# Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'#'*80}\n")
    
    if args.with_coverage:
        coverage_path = Path('htmlcov/index.html').absolute()
        print(f"Coverage report generated at: {coverage_path}")
        print(f"Open with: start {coverage_path}")
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
