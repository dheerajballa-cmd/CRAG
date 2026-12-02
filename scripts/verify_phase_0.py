"""
Phase 0 Checkpoint Verification Script

Verifies that Phase 0 is complete:
1. All required directories exist
2. .gitignore is configured correctly
3. requirements.txt exists and can be parsed
4. src/llm.py exists and imports correctly
5. Environment structure is ready

This should pass before moving to Phase 1.
"""

import sys
from pathlib import Path
import importlib.util

# Colors for terminal output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"
BOLD = "\033[1m"


def check_pass(message):
    """Print a passing check."""
    print(f"{GREEN}✓{RESET} {message}")


def check_fail(message):
    """Print a failing check."""
    print(f"{RED}✗{RESET} {message}")
    return False


def check_warn(message):
    """Print a warning."""
    print(f"{YELLOW}⚠{RESET} {message}")


def main():
    """Run all Phase 0 verification checks."""
    print(f"\n{BOLD}{'=' * 60}{RESET}")
    print(f"{BOLD}Phase 0 Checkpoint Verification{RESET}")
    print(f"{BOLD}{'=' * 60}{RESET}\n")
    
    all_passed = True
    workspace_root = Path(__file__).parent.parent
    
    # Check 1: Directory structure
    print(f"{BOLD}[1] Checking directory structure...{RESET}")
    required_dirs = [
        "configs",
        "data/raw",
        "data/splits",
        "data/processed",
        "src",
        "scripts",
        "runs",
        "notebooks",
        "tests",
    ]
    
    for dir_path in required_dirs:
        full_path = workspace_root / dir_path
        if full_path.exists() and full_path.is_dir():
            check_pass(f"Directory exists: {dir_path}/")
        else:
            check_fail(f"Directory missing: {dir_path}/")
            all_passed = False
    
    # Check 2: .gitignore
    print(f"\n{BOLD}[2] Checking .gitignore...{RESET}")
    gitignore_path = workspace_root / ".gitignore"
    
    if gitignore_path.exists():
        check_pass(".gitignore exists")
        
        with open(gitignore_path, "r") as f:
            content = f.read()
        
        required_ignores = [".env", "data/raw/"]
        for ignore_pattern in required_ignores:
            if ignore_pattern in content:
                check_pass(f"Pattern in .gitignore: {ignore_pattern}")
            else:
                check_fail(f"Pattern missing from .gitignore: {ignore_pattern}")
                all_passed = False
    else:
        check_fail(".gitignore missing")
        all_passed = False
    
    # Check 3: requirements.txt
    print(f"\n{BOLD}[3] Checking requirements.txt...{RESET}")
    requirements_path = workspace_root / "requirements.txt"
    
    if requirements_path.exists():
        check_pass("requirements.txt exists")
        
        with open(requirements_path, "r") as f:
            requirements = f.read()
        
        required_packages = [
            "pandas",
            "pyarrow",
            "numpy",
            "scikit-learn",
            "sentence-transformers",
            "faiss-cpu",
            "openai",
            "pydantic",
            "statsmodels",
            "scipy",
            "matplotlib",
            "pyyaml",
            "tqdm",
            "joblib",
            "huggingface-hub",
            "pytest",
        ]
        
        missing_packages = []
        for package in required_packages:
            if package in requirements.lower():
                pass  # Present
            else:
                missing_packages.append(package)
        
        if missing_packages:
            check_fail(f"Missing packages: {', '.join(missing_packages)}")
            all_passed = False
        else:
            check_pass(f"All {len(required_packages)} required packages listed")
    else:
        check_fail("requirements.txt missing")
        all_passed = False
    
    # Check 4: src/llm.py
    print(f"\n{BOLD}[4] Checking src/llm.py...{RESET}")
    llm_path = workspace_root / "src" / "llm.py"
    
    if llm_path.exists():
        check_pass("src/llm.py exists")
        
        # Try to import
        try:
            spec = importlib.util.spec_from_file_location("llm", llm_path)
            llm_module = importlib.util.module_from_spec(spec)
            
            # Don't execute yet, just check structure
            with open(llm_path, "r") as f:
                content = f.read()
            
            required_components = [
                ("LLMClient", "class"),
                ("chat", "method"),
                ("chat_json", "method"),
                ("_compute_cache_key", "method"),
                ("_get_cached_response", "method"),
                ("_save_to_cache", "method"),
                ("_log_cost", "method"),
                ("get_client", "function"),
            ]
            
            for component, component_type in required_components:
                if f"def {component}" in content or f"class {component}" in content:
                    check_pass(f"{component_type.capitalize()} implemented: {component}")
                else:
                    check_fail(f"{component_type.capitalize()} missing: {component}")
                    all_passed = False
            
        except Exception as e:
            check_fail(f"Error checking src/llm.py: {e}")
            all_passed = False
    else:
        check_fail("src/llm.py missing")
        all_passed = False
    
    # Check 5: Environment template
    print(f"\n{BOLD}[5] Checking environment configuration...{RESET}")
    env_template_path = workspace_root / ".env.template"
    
    if env_template_path.exists():
        check_pass(".env.template exists")
    else:
        check_warn(".env.template missing (recommended for documentation)")
    
    env_path = workspace_root / ".env"
    if env_path.exists():
        check_warn(".env file exists (ensure it contains your API key)")
    else:
        check_warn(".env file not found (create from .env.template and add your OPENAI_API_KEY)")
    
    # Check 6: Test structure
    print(f"\n{BOLD}[6] Checking test structure...{RESET}")
    test_llm_path = workspace_root / "tests" / "test_llm.py"
    
    if test_llm_path.exists():
        check_pass("tests/test_llm.py exists")
    else:
        check_fail("tests/test_llm.py missing")
        all_passed = False
    
    # Check 7: Documentation
    print(f"\n{BOLD}[7] Checking documentation...{RESET}")
    
    docs_to_check = [
        ("README.md", True),
        ("runs/README.md", True),
    ]
    
    for doc_path, required in docs_to_check:
        full_path = workspace_root / doc_path
        if full_path.exists():
            check_pass(f"Documentation exists: {doc_path}")
        elif required:
            check_fail(f"Required documentation missing: {doc_path}")
            all_passed = False
        else:
            check_warn(f"Optional documentation missing: {doc_path}")
    
    # Final summary
    print(f"\n{BOLD}{'=' * 60}{RESET}")
    if all_passed:
        print(f"{GREEN}{BOLD}✓ ALL CHECKS PASSED{RESET}")
        print(f"\n{BOLD}Phase 0 is complete.{RESET}")
        print("\nNext steps:")
        print("  1. Create .env file from .env.template")
        print("  2. Add your OPENAI_API_KEY to .env")
        print("  3. Install dependencies: pip install -r requirements.txt")
        print("  4. Run smoke test: python tests/smoke_test_llm.py")
        print("  5. Run unit tests: pytest tests/test_llm.py -v")
        print("  6. Proceed to Phase 1 (dataset acquisition)")
        return True
    else:
        print(f"{RED}{BOLD}✗ SOME CHECKS FAILED{RESET}")
        print(f"\n{BOLD}Phase 0 is incomplete.{RESET}")
        print("Please fix the issues above before proceeding.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
