## Enhancement: Filter script discovery and exclude non-executable files

Currently, all .py files are discovered, including files like `__init__.py` or scripts without a main block. Suggestion: Filter out `__init__.py` and optionally check for a main block. This would make the script runner more robust and avoid listing non-executable scripts.