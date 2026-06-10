import pytest
from src.state import initial_state


@pytest.fixture
def base_state():
    return initial_state("url", "https://www.saucedemo.com")


@pytest.fixture
def user_story_state():
    return initial_state(
        "user_story",
        "As a user, I want to log in with my email and password so I can access my dashboard.",
    )


@pytest.fixture
def sample_scenarios():
    return [
        {
            "name": "successful_login",
            "type": "happy_path",
            "description": "Test a successful login with valid credentials",
            "precondition": "User has valid credentials",
            "steps": ["Navigate to page", "Fill username", "Fill password", "Click login"],
            "assertion": "User is redirected to inventory page",
            "selector_hints": ["#user-name", "#password", "input[type='submit']"],
        },
        {
            "name": "invalid_password",
            "type": "negative",
            "description": "Test login with wrong password",
            "precondition": "User has a valid username",
            "steps": ["Navigate to page", "Fill username", "Fill wrong password", "Click login"],
            "assertion": "Error message is displayed",
            "selector_hints": ["#user-name", "#password", "input[type='submit']"],
        },
    ]


@pytest.fixture
def valid_generated_code():
    return '''import pytest
from playwright.sync_api import sync_playwright, expect

BASE_URL = "https://www.saucedemo.com"

@pytest.fixture
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(10000)
        yield page
        context.close()
        browser.close()

def test_successful_login(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "standard_user")
    page.fill("#password", "secret_sauce")
    page.click("input[type=\\'submit\\']")
    expect(page).to_have_url(f"{BASE_URL}/inventory.html")
'''


@pytest.fixture
def state_with_context(base_state):
    return {
        **base_state,
        "page_context": (
            "Page title: Swag Labs\nURL: https://www.saucedemo.com/\n\n"
            "Input fields:\n  type=text name='user-name' id='user-name'\n"
            "  type=password name='password' id='password'\n\n"
            "Buttons and CTAs:\n  - Login\n"
        ),
    }


@pytest.fixture
def state_with_scenarios(state_with_context, sample_scenarios):
    return {**state_with_context, "test_scenarios": sample_scenarios}


@pytest.fixture
def state_with_code(state_with_scenarios, valid_generated_code):
    return {**state_with_scenarios, "generated_code": valid_generated_code}