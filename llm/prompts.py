"""Prompt templates for LLM operations in the test case refresh pipeline."""

# System prompts
SYSTEM_QA_ANALYST = """You are a QA analyst with expertise in software testing and requirements analysis.
Provide clear, structured analysis in JSON format as requested."""

SYSTEM_TEST_DESIGNER = """You are a test case designer with expertise in GUI testing, test design methods,
and quality assurance. Create well-structured test cases in JSON format as requested."""

SYSTEM_REQUIREMENTS_ANALYST = """You are a requirements analyst with expertise in extracting and analyzing
functional requirements from technical specifications. Provide structured analysis in JSON format."""

# ============================================================================
# FS Parser Prompts
# ============================================================================

FS_EXTRACTION_PROMPT = """Extract functional requirements from the following text content.

TEXT CONTENT:
{raw_text}

INSTRUCTIONS:
1. Identify all functional requirements (features, user interactions, system behaviors)
2. For each requirement, extract:
   - A unique identifier (use format: FS-001, FS-002, etc.)
   - A concise title
   - Detailed description
   - Keywords/tags for matching

3. Return as JSON array with this exact structure:
```json
{{
  "requirements": [
    {{
      "id": "FS-001",
      "title": "User Login Authentication",
      "description": "System shall authenticate users with username and password",
      "keywords": ["login", "authentication", "password", "username"]
    }}
  ]
}}
```

Return ONLY valid JSON, no additional text."""

# ============================================================================
# Test Case Parser Prompts
# ============================================================================

TESTCASE_EXTRACTION_PROMPT = """Extract test cases from the following content.

CONTENT:
{raw_text}

INSTRUCTIONS:
1. Identify all test cases (test steps, expected results, test data)
2. For each test case, extract:
   - A unique identifier (use format: TC-001, TC-002, etc.)
   - A concise title
   - Preconditions
   - Test steps (as numbered list)
   - Expected result
   - Test type (functional, UI, boundary, etc.)
   - Priority (P0, P1, P2, P3)
   - Input data (if any)
   - Test environment (if any)

3. Return as JSON array with this exact structure:
```json
{{
  "test_cases": [
    {{
      "id": "TC-001",
      "title": "Login with valid credentials",
      "preconditions": "User account exists and is not locked",
      "steps": ["1. Navigate to login page", "2. Enter valid username", "3. Enter valid password", "4. Click login button"],
      "expected_result": "User is logged in and redirected to dashboard",
      "test_type": "Functional",
      "priority": "P0",
      "input_data": "username: testuser, password: Pass123!",
      "test_environment": "Chrome browser, Windows 10"
    }}
  ]
}}
```

Return ONLY valid JSON, no additional text."""

# ============================================================================
# Semantic Matching Prompts
# ============================================================================

MATCHING_PROMPT = """Match test cases to functional requirements based on semantic similarity.

FUNCTIONAL REQUIREMENTS:
{requirements_json}

TEST CASES:
{testcases_json}

INSTRUCTIONS:
1. For each test case, identify which functional requirement(s) it tests
2. Calculate a confidence score (0.0-1.0) for each match
3. Consider:
   - Direct keyword matches
   - Semantic similarity (synonyms, related concepts)
   - Test coverage (does the test actually verify the requirement?)
4. Only include matches with confidence >= {min_confidence}

Return as JSON with this exact structure:
```json
{{
  "matches": [
    {{
      "test_case_id": "TC-001",
      "requirement_id": "FS-001",
      "confidence": 0.85,
      "reasoning": "Test verifies user login which directly tests authentication requirement"
    }}
  ]
}}
```

Return ONLY valid JSON, no additional text."""

# ============================================================================
# Coverage Quality Assessment Prompts
# ============================================================================

COVERAGE_QUALITY_PROMPT = """Assess the coverage quality of test cases for a functional requirement.

REQUIREMENT:
{requirement_json}

MATCHED TEST CASES:
{testcases_json}

INSTRUCTIONS:
1. Evaluate if the matched test cases adequately cover the requirement
2. Consider:
   - Positive test cases (happy path)
   - Negative test cases (error handling)
   - Boundary conditions (limits, edge cases)
   - Different user scenarios

3. Classify coverage as:
   - "covered": Requirement is well-tested from multiple angles
   - "partial": Some aspects are tested but gaps exist
   - "gap": No effective test coverage

4. Provide reasoning for your classification

Return as JSON with this exact structure:
```json
{{
  "requirement_id": "FS-001",
  "status": "covered",
  "reasoning": "Test cases cover positive login, invalid credentials, and account lockout scenarios",
  "gaps": []
}}
```

Return ONLY valid JSON, no additional text."""

# ============================================================================
# Format Quality Check Prompts
# ============================================================================

FORMAT_QUALITY_PROMPT = """Evaluate the format quality and automation-readiness of test cases.

TEST CASES:
{testcases_json}

INSTRUCTIONS:
1. For each test case, check:
   - All required fields are present and non-empty
   - Steps are clear, specific, and executable
   - Expected results are specific and verifiable
   - Pre-conditions are adequate
   - Input data is specific (not generic)

2. Evaluate automation-readiness (0.0-1.0):
   - 0.8-1.0: Clear steps, specific elements, can be automated
   - 0.5-0.79: Vague but interpretable, needs clarification
   - 0.0-0.49: Too vague, cannot be automated

3. Identify specific issues and suggest improvements

Return as JSON with this exact structure:
```json
{{
  "test_cases": [
    {{
      "id": "TC-001",
      "format_issues": ["Step 2 is vague: 'Enter username' should specify field name"],
      "automation_readiness": 0.75,
      "suggestions": ["Change step 2 to: 'Enter username in the Username field on the login form'"]
    }}
  ]
}}
```

Return ONLY valid JSON, no additional text."""

# ============================================================================
# Test Case Generation Prompts
# ============================================================================

TESTCASE_GENERATION_PROMPT = """Generate test cases for uncovered functional requirements.

UNCOVERED REQUIREMENTS:
{requirements_json}

GUIDELINES:
{guidelines_text}

INSTRUCTIONS:
1. For each uncovered requirement, generate test cases using these design methods:
   - Equivalence Partitioning: divide inputs into valid and invalid classes
   - Boundary Value Analysis: test at limits (min, max, min-1, max+1)
   - Scenario Method: happy path and exception scenarios
   - State Transition: different states and transitions

2. Each test case should include:
   - Unique ID (format: GEN-001, GEN-002, etc.)
   - Clear, specific title
   - Detailed preconditions
   - Numbered, executable steps
   - Specific, verifiable expected result
   - Test type (Functional, UI, Boundary, etc.)
   - Priority (P0=highest, P3=lowest)
   - Specific input data
   - Test environment

3. Aim for comprehensive coverage:
   - Positive test cases (happy path)
   - Negative test cases (invalid input, error handling)
   - Boundary cases (limits, edge values)

Return as JSON with this exact structure:
```json
{{
  "generated_test_cases": [
    {{
      "id": "GEN-001",
      "requirement_id": "FS-001",
      "title": "Login with valid credentials",
      "preconditions": "User account 'testuser' exists and is active",
      "steps": ["1. Navigate to login page", "2. Enter 'testuser' in Username field", "3. Enter 'Pass123!' in Password field", "4. Click the Login button"],
      "expected_result": "User is authenticated and redirected to dashboard. Welcome message displays 'Hello testuser'",
      "test_type": "Functional",
      "priority": "P0",
      "input_data": "username: testuser, password: Pass123!",
      "test_environment": "Chrome 120+, Windows 10, 1920x1080 resolution"
    }}
  ]
}}
```

Return ONLY valid JSON, no additional text."""

# ============================================================================
# Format Fix Prompts
# ============================================================================

FORMAT_FIX_PROMPT = """Fix format issues in test cases based on identified problems.

TEST CASE:
{testcase_json}

ISSUES:
{issues_json}

INSTRUCTIONS:
1. Fix the identified format issues while preserving the test case's intent
2. Make steps more specific and automation-ready
3. Ensure all required fields are present
4. Return the corrected test case

Return as JSON with this exact structure:
```json
{{
  "id": "TC-001",
  "title": "Corrected title",
  "preconditions": "Corrected preconditions",
  "steps": ["1. Corrected step 1", "2. Corrected step 2"],
  "expected_result": "Corrected expected result",
  "test_type": "Functional",
  "priority": "P0",
  "input_data": "Corrected input data",
  "test_environment": "Corrected environment",
  "changes_made": ["Fixed step 2 to be more specific", "Added missing preconditions"]
}}
```

Return ONLY valid JSON, no additional text."""
