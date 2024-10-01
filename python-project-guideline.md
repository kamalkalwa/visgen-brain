# Detailed Python Project Guideline

## 1. Project Structure

### 1.1 Directory Layout
```
project_root/
│
├── src/
│   ├── project_name/
│   │   ├── __init__.py
│   │   ├── module1.py
│   │   ├── module2.py
│   │   └── subpackage/
│   │       ├── __init__.py
│   │       └── module3.py
│
├── tests/
│   ├── __init__.py
│   ├── test_module1.py
│   ├── test_module2.py
│   └── test_subpackage/
│       ├── __init__.py
│       └── test_module3.py
│
├── docs/
│   ├── conf.py
│   ├── index.rst
│   └── api.rst
│
├── scripts/
│   └── utility_script.py
│
├── requirements.txt
├── setup.py
├── README.md
├── LICENSE
└── .gitignore
```

### 1.2 File Naming
- Use lowercase with underscores for module names: `my_module.py`
- Use CamelCase for class names: `MyClass`
- Prefix test files with `test_`: `test_my_module.py`

## 2. Code Style and Best Practices

### 2.1 Follow PEP 8

1. Code Layout and Formatting
   1.1. Use 4 spaces for indentation (no tabs).
   1.2. Limit all lines to a maximum of 79 characters for code, 72 for comments and docstrings.
   1.3. Use blank lines to separate functions and classes, and larger blocks inside functions.
   1.4. Use two blank lines before top-level classes and functions.
   1.5. Use single blank line between methods in a class.
   1.6. Use spaces around operators and after commas, but not directly inside parentheses, brackets or braces.
   1.7. Write each statement on a separate line.
   1.8. Use parentheses sparingly for line continuation.

2. Naming Conventions
   2.1. Use snake_case for function and variable names.
   2.2. Use PascalCase for class names.
   2.3. Use UPPER_CASE for constants.
   2.4. Use single leading underscore for non-public methods and instance variables.
   2.5. Use double leading underscore for name mangling in classes.
   2.6. Use meaningful and descriptive names.
   2.7. Avoid single-letter names except for counters or iterators.
   2.8. Avoid names that conflict with Python keywords.

3. Imports
   3.1. Place imports at the top of the file, after any module comments and docstrings.
   3.2. Group imports in the following order: standard library, third-party, local application/library.
   3.3. Use absolute imports.
   3.4. Avoid wildcard imports (from module import *).
   3.5. Use multi-line imports for better readability when importing many names.
   3.6. Avoid circular imports.

4. String Formatting
   4.1. Prefer f-strings for string formatting.
   4.2. Use r-prefix for raw strings when dealing with regular expressions or Windows paths.
   4.3. Use triple quotes for multi-line strings.

5. Containers and Comprehensions
   5.1. Use list comprehensions instead of map() or filter() where possible.
   5.2. Use dictionary comprehensions and set comprehensions where appropriate.
   5.3. Avoid using comprehensions for complex operations; prefer readability.
   5.4. Use enumerate() when you need both index and value from an iterable.

6. Functions
   6.1. Keep functions focused on a single task.
   6.2. Use type hints for function arguments and return values.
   6.3. Use keyword-only arguments to prevent confusion in function calls.
   6.4. Use *args and **kwargs when you need to accept arbitrary arguments.
   6.5. Use default argument values instead of conditionals inside functions.
   6.6. Avoid mutable default arguments.
   6.7. Use docstrings to explain function behavior, arguments, and return values.

7. Classes
   7.1. Follow the Single Responsibility Principle.
   7.2. Use @property for getter-like methods and attribute access control.
   7.3. Use @classmethod for alternative constructors.
   7.4. Use @staticmethod for methods that don't access instance or class state.
   7.5. Implement __repr__ for all classes for debugging purposes.
   7.6. Use Abstract Base Classes (ABC) to define interfaces.
   7.7. Prefer composition over inheritance when possible.
   7.8. Use multiple inheritance sparingly and prefer mixins.

8. Modules and Packages
   8.1. Keep modules focused on a single responsibility.
   8.2. Use __all__ to explicitly declare the public API.
   8.3. Use relative imports for intra-package references.
   8.4. Organize related modules into packages.
   8.5. Use __init__.py files to structure packages.

9. Error Handling
   9.1. Use exceptions for error handling instead of returning error codes.
   9.2. Create custom exceptions for specific error cases.
   9.3. Use context managers (with statement) for resource management.
   9.4. Use try/except blocks to catch specific exceptions.
   9.5. Avoid bare except clauses.
   9.6. Use else clauses for code that should run only when no exception occurs.
   9.7. Use finally clauses for cleanup actions.

10. Performance Optimization
    10.1. Profile your code before optimizing.
    10.2. Use appropriate data structures (e.g., sets for membership testing).
    10.3. Use generators for working with large datasets.
    10.4. Use built-in functions and standard library modules when possible.
    10.5. Avoid premature optimization.

11. Concurrency and Parallelism
    11.1. Use asyncio for I/O-bound concurrency.
    11.2. Use multiprocessing for CPU-bound parallelism.
    11.3. Use threading for I/O-bound concurrency when asyncio is not suitable.
    11.4. Use concurrent.futures for easy parallelism.
    11.5. Be aware of the Global Interpreter Lock (GIL) limitations.

12. Design Patterns
    12.1. Implement Pythonic versions of common design patterns.
    12.2. Use decorators to implement the Decorator pattern.
    12.3. Use context managers for the Resource Acquisition Is Initialization (RAII) pattern.
    12.4. Implement the Iterator pattern using generator functions.
    12.5. Use @classmethod for the Factory Method pattern.

13. Code Organization and Project Structure
    13.1. Follow a consistent project structure.
    13.2. Separate concerns: split code into logical modules and packages.
    13.3. Use src layout for installable packages.
    13.4. Keep configuration separate from code.
    13.5. Use __main__.py for executable scripts.

14. Dependency Management
    14.1. Use virtual environments for project isolation.
    14.2. Specify exact versions of dependencies in requirements.txt or setup.py.
    14.3. Use pip-tools or Poetry for dependency management.
    14.4. Regularly update and audit dependencies for security vulnerabilities.

15. Version Control Best Practices
    15.1. Use meaningful commit messages.
    15.2. Make small, focused commits.
    15.3. Use feature branches for development.
    15.4. Perform code reviews before merging into main branches.
    15.5. Use .gitignore to exclude unnecessary files.

16. Security Best Practices
    16.1. Never store sensitive information (passwords, API keys) in code.
    16.2. Use environment variables or secure vaults for sensitive data.
    16.3. Sanitize user inputs to prevent injection attacks.
    16.4. Use parameterized queries when working with databases.
    16.5. Keep dependencies up-to-date to avoid known vulnerabilities.

17. Logging
    17.1. Use the logging module instead of print statements.
    17.2. Configure appropriate log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    17.3. Include contextual information in log messages.
    17.4. Use structured logging for better log analysis.
    17.5. Avoid logging sensitive information.

18. Code Quality Tools
    18.1. Use a linter (e.g., pylint, flake8) to check code quality.
    18.2. Use a formatter (e.g., black) to maintain consistent code style.
    18.3. Use mypy for static type checking.
    18.4. Use isort to sort and organize imports.
    18.5. Integrate these tools into your CI/CD pipeline.

19. API Design
    19.1. Design clear and intuitive APIs.
    19.2. Use consistent naming conventions across your API.
    19.3. Provide sensible default values for function parameters.
    19.4. Use keyword-only arguments for clarity in complex functions.
    19.5. Design for extensibility, but implement only what's necessary.

20. Memory Management
    20.1. Be aware of Python's memory management and garbage collection.
    20.2. Use context managers to ensure timely resource cleanup.
    20.3. Be cautious with circular references, especially when defining __del__ methods.
    20.4. Use weak references when appropriate to avoid reference cycles.
    20.5. Profile memory usage for large applications or data processing tasks.

21. Pythonic Idioms
    21.1. Use list/set/dict comprehensions when appropriate.
    21.2. Use the 'in' operator for membership tests.
    21.3. Use the 'if x is not None' idiom instead of 'if not x is None'.
    21.4. Use 'for' loops instead of 'while' loops when possible.
    21.5. Use tuple unpacking for multiple assignment.
    21.6. Use the 'with' statement for resource management.
    21.7. Use 'try/except' for error handling instead of 'if/else' chains.

22. Type Hinting
    22.1. Use type hints for function arguments and return values.
    22.2. Use Optional[] for values that could be None.
    22.3. Use Union[] for values that could be one of several types.
    22.4. Use TypeVar for generic types.
    22.5. Use Protocol for structural subtyping.
    22.6. Use Literal for restricting values to a specific set.

23. Metaclasses and Descriptors
    23.1. Use metaclasses sparingly and only when necessary.
    23.2. Implement descriptors for reusable attribute management logic.
    23.3. Use properties as a simpler alternative to descriptors when possible.
    23.4. Be aware of method resolution order (MRO) in multiple inheritance scenarios.

### 2.2 Naming Conventions
- Functions, variables, and methods: `lowercase_with_underscores`
  ```python
  def calculate_total(items):
      total_price = sum(item.price for item in items)
      return total_price
  ```
- Classes: `CapitalizedWords`
  ```python
  class UserProfile:
      def __init__(self, username, email):
          self.username = username
          self.email = email
  ```
- Constants: `ALL_CAPS_WITH_UNDERSCORES`
  ```python
  MAX_CONNECTIONS = 100
  DEFAULT_TIMEOUT = 30
  ```
- Protected members: prefix with single underscore `_protected_member`
  ```python
  class Database:
      def __init__(self):
          self._connection = None
  ```
- Private members: prefix with double underscore `__private_member`
  ```python
  class User:
      def __init__(self, password):
          self.__password = self._hash_password(password)
  ```
- Use meaningful and descriptive names
  - Avoid single-letter variables (except for counters in short loops)
  - Be specific: `user_age` instead of `a`, `items_count` instead of `n`

### 2.3 Imports
- Group imports in the following order, with a blank line between each group:
  1. Standard library imports
  2. Related third-party imports
  3. Local application/library-specific imports
- Use absolute imports when possible
- Avoid wildcard imports (`from module import *`)
- Each import should be on a separate line
  ```python
  import os
  import sys
  
  import numpy as np
  import pandas as pd
  
  from myproject.models import User
  from myproject.utils import helper_function
  ```
- For very long import statements, use parentheses for line continuation:
  ```python
  from myproject.very_long_module_name import (
      function_one,
      function_two,
      function_three,
  )
  ```

### 2.4 String Formatting
- Prefer f-strings for string formatting:
  ```python
  name = "Alice"
  age = 30
  print(f"Hello, {name}! You are {age} years old.")
  ```
- Use `r` prefix for raw strings when dealing with regular expressions or Windows paths:
  ```python
  pattern = r'\d+'
  windows_path = r'C:\Users\Username\Documents'
  ```
- For logging, use percent formatting to delay string construction:
  ```python
  logging.info("User %s logged in from %s", username, ip_address)
  ```

### 2.5 Conditional Statements
- Use inline comparisons for boolean values:
  ```python
  # Good
  if is_valid:
      process_data()
  
  # Avoid
  if is_valid == True:
      process_data()
  ```
- Use `if x is not None` instead of `if not x is None`
- Prefer positive conditions:
  ```python
  # Good
  if is_valid:
      process_data()
  else:
      handle_invalid_data()
  
  # Avoid
  if not is_invalid:
      process_data()
  else:
      handle_invalid_data()
  ```

### 2.6 Loops
- Use `enumerate()` when you need both index and value:
  ```python
  for i, item in enumerate(items):
      print(f"Item {i}: {item}")
  ```
- Use list comprehensions for simple transformations:
  ```python
  squares = [x**2 for x in range(10)]
  ```
- But prefer readability over compactness for complex operations:
  ```python
  # Good
  result = []
  for item in items:
      if is_valid(item):
          result.append(process(item))
  
  # Avoid if too complex
  result = [process(item) for item in items if is_valid(item)]
  ```

### 2.7 Functions and Methods
- Keep functions focused on a single task
- Use default arguments sparingly and only for immutable types:
  ```python
  def greet(name, greeting="Hello"):
      return f"{greeting}, {name}!"
  ```
- Use `*args` and `**kwargs` when you need to accept arbitrary arguments:
  ```python
  def flexible_function(*args, **kwargs):
      for arg in args:
          print(arg)
      for key, value in kwargs.items():
          print(f"{key}: {value}")
  ```
- Return early to avoid deep nesting:
  ```python
  def process_user(user):
      if not user.is_active:
          return "User is inactive"
      
      if user.is_admin:
          return "User is admin"
      
      # Process regular active user
      return "Regular user processed"
  ```

### 2.8 Classes
- Use `@property` decorator for getter-like methods:
  ```python
  class Circle:
      def __init__(self, radius):
          self._radius = radius
      
      @property
      def area(self):
          return 3.14 * self._radius ** 2
  ```
- Use `@classmethod` for alternative constructors:
  ```python
  class Date:
      def __init__(self, year, month, day):
          self.year = year
          self.month = month
          self.day = day
      
      @classmethod
      def from_string(cls, date_string):
          year, month, day = map(int, date_string.split('-'))
          return cls(year, month, day)
  ```
- Use `@staticmethod` for methods that don't access instance or class attributes:
  ```python
  class MathOperations:
      @staticmethod
      def add(a, b):
          return a + b
  ```

### 2.9 Error Handling
- Use specific exceptions instead of bare `except` clauses:
  ```python
  try:
      value = int(user_input)
  except ValueError:
      print("Please enter a valid number")
  ```
- Use `else` clause for code that should run only if no exceptions were raised:
  ```python
  try:
      data = process_file(filename)
  except IOError:
      print("Error reading file")
  else:
      print("File processed successfully")
      use_data(data)
  ```
- Use `finally` for cleanup actions:
  ```python
  file = open('data.txt', 'r')
  try:
      data = file.read()
      process_data(data)
  finally:
      file.close()
  ```

### 2.10 Context Managers
- Use context managers for resource management:
  ```python
  with open('file.txt', 'r') as file:
      content = file.read()
  ```
- Create custom context managers using the `contextlib` module:
  ```python
  from contextlib import contextmanager
  
  @contextmanager
  def temporary_change(obj, attr, value):
      original = getattr(obj, attr)
      setattr(obj, attr, value)
      try:
          yield
      finally:
          setattr(obj, attr, original)
  ```

### 2.11 Decorators
- Use decorators to factor out common function/method behaviors:
  ```python
  def log_execution_time(func):
      @wraps(func)
      def wrapper(*args, **kwargs):
          start_time = time.time()
          result = func(*args, **kwargs)
          end_time = time.time()
          print(f"{func.__name__} took {end_time - start_time:.2f} seconds")
          return result
      return wrapper
  
  @log_execution_time
  def slow_function():
      time.sleep(2)
  ```

### 2.12 Generators
- Use generators for large datasets to save memory:
  ```python
  def fibonacci_generator(n):
      a, b = 0, 1
      for _ in range(n):
          yield a
          a, b = b, a + b
  ```

### 2.13 Type Hinting
- Use type hints for function arguments and return values:
  ```python
  from typing import List, Dict, Optional
  
  def process_users(users: List[Dict[str, str]]) -> Optional[str]:
      for user in users:
          name = user.get('name')
          if name:
              return name
      return None
  ```
- Use `Optional` for arguments that could be None:
  ```python
  def greet(name: Optional[str] = None) -> str:
      if name is None:
          name = "Guest"
      return f"Hello, {name}!"
  ```

### 2.14 Comments and Documentation

- Write self-documenting code, use comments only when necessary
- Use docstrings for all public modules, functions, classes, and methods.
- Follow a consistent docstring format (e.g., Google style, NumPy style).
- Keep comments up-to-date with code changes.
- Write self-documenting code; use comments only when necessary.
- Use type hints to improve code readability and enable static type checking.
- Use inline comments sparingly, and only to explain complex algorithms or non-obvious decisions:
  ```python
  # Adjust for leap years
  days_in_month = 29 if (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0) else 28
  ```
- Use docstrings for all public modules, functions, classes, and methods:
  ```python
  def complex_function(arg1: int, arg2: str) -> bool:
      """
      Short description of function.

      Longer description explaining the function's behavior,
      any assumptions, and complex logic.

      Args:
          arg1: Description of arg1.
          arg2: Description of arg2.

      Returns:
          Description of return value.

      Raises:
          ValueError: Description of when this error is raised.

      Example:
          >>> complex_function(1, "test")
          True
      """
      # Function implementation
  ```

### 2.15 Performance Considerations
- Use `''.join(list_of_strings)` instead of string concatenation in loops
- Use list comprehensions instead of `map()` and `filter()` for better readability:
  ```python
  # Good
  squares = [x**2 for x in range(10)]
  
  # Avoid
  squares = list(map(lambda x: x**2, range(10)))
  ```
- Use `set` for membership tests when working with large collections:
  ```python
  large_list = list(range(10000))
  lookup_set = set(large_list)
  
  # Faster
  if 5000 in lookup_set:
      print("Found")
  ```

### 2.16 Asynchronous Programming
- Use `async`/`await` syntax for asynchronous code:
  ```python
  import asyncio
  
  async def fetch_data(url):
      # Simulating an API call
      await asyncio.sleep(1)
      return f"Data from {url}"
  
  async def main():
      tasks = [fetch_data(f"http://example.com/{i}") for i in range(5)]
      results = await asyncio.gather(*tasks)
      for result in results:
          print(result)
  
  asyncio.run(main())
  ```

### 2.17 File and Directory Operations
- Use `pathlib` for file and directory operations instead of `os.path`:
  ```python
  from pathlib import Path
  
  data_dir = Path("data")
  file_path = data_dir / "input.txt"
  
  if file_path.exists():
      with file_path.open('r') as file:
          content = file.read()
  ```

Remember, while these guidelines promote consistency and best practices, the most important rule is to be consistent within your project. If you need to deviate from these guidelines for a good reason, document your decision and apply it consistently throughout the project.

## 3. Documentation

### 3.1 Docstrings
- Use Google-style docstrings:
  ```python
  def function_name(param1: int, param2: str) -> bool:
      """Short description of function.

      Longer description if necessary.

      Args:
          param1: Description of param1.
          param2: Description of param2.

      Returns:
          Description of return value.

      Raises:
          ValueError: Description of when this error is raised.
      """
      # Function implementation
  ```

### 3.2 Comments
- Use comments sparingly; strive for self-documenting code
- Use inline comments to explain complex algorithms or non-obvious decisions

### 3.3 Type Hinting
- Use type hints for function arguments and return values:
  ```python
  def greet(name: str) -> str:
      return f"Hello, {name}!"
  ```

## 4. Testing

Write unit tests for all functions and methods.
Use pytest for writing and running tests.
Aim for high test coverage (at least 80%).
Use mock objects to isolate units of code for testing.
Write integration tests for testing multiple components together.
Use parameterized tests to test multiple scenarios.

### 4.1 Test Framework
- Use pytest for writing and running tests

### 4.2 Test File Structure
- Mirror the structure of your `src/` directory in your `tests/` directory
- Name test files with `test_` prefix: `test_module.py`

### 4.3 Writing Tests
- Use descriptive test function names: `test_user_creation_with_valid_data`
- Use pytest fixtures for setup and teardown
- Aim for high test coverage (at least 80%)

### 4.4 Running Tests
- Run tests using `pytest` command
- Use `pytest-cov` for coverage reports

## 5. Dependency Management

### 5.1 Virtual Environments
- Use `venv` or `virtualenv` to create isolated Python environments

### 5.2 Requirements
- Maintain `requirements.txt` for production dependencies
- Use `requirements-dev.txt` for development and testing dependencies
- Specify exact versions of dependencies to ensure reproducibility

## 6. Version Control (Git)

### 6.1 Branching Strategy
- Use feature branches for development
- Use pull requests for code reviews before merging to main branch

### 6.2 Commit Messages
- Use clear, descriptive commit messages
- Follow the format: `<type>: <subject>`
  - Types: feat, fix, docs, style, refactor, test, chore
  - Example: `feat: add user authentication`

### 6.3 .gitignore
- Include a comprehensive `.gitignore` file to exclude unnecessary files

## 7. Code Quality Tools

### 7.1 Linting
- Use `flake8` for linting
- Configure linting rules in `setup.cfg` or `.flake8`

### 7.2 Formatting
- Use `black` for automatic code formatting
- Configure `black` in `pyproject.toml`

### 7.3 Type Checking
- Use `mypy` for static type checking

## 8. Packaging

### 8.1 setup.py
- Use `setup.py` for package configuration
- Include all necessary metadata (name, version, author, etc.)

### 8.2 Distribution
- Use `setuptools` for building distributions
- Create both source and wheel distributions

## 9. Continuous Integration/Continuous Deployment (CI/CD)

### 9.1 CI Pipeline
- Use GitHub Actions or GitLab CI for automated testing and linting
- Run tests on multiple Python versions if applicable

### 9.2 CD Pipeline
- Automate package building and distribution to PyPI

## 10. Security

### 10.1 Dependency Scanning
- Use tools like `safety` to check for known vulnerabilities in dependencies

### 10.2 Secret Management
- Never commit secrets (API keys, passwords) to version control
- Use environment variables or secure secret management tools

## 11. Performance

### 11.1 Profiling
- Use `cProfile` for performance profiling
- Optimize critical paths based on profiling results

### 11.2 Asynchronous Programming
- Use `asyncio` for I/O-bound operations when appropriate

Remember to regularly review and update these guidelines as your project evolves and as new best practices emerge in the Python community.
