import pytest
from playwright.sync_api import sync_playwright, expect

BASE_URL = "https://www.saucedemo.com"


@pytest.fixture
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        yield page
        context.close()
        browser.close()


def test_happy_path_login(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "standard_user")
    page.fill("#password", "secret_sauce")
    page.click("input[type='submit']")
    expect(page).to_have_url("https://www.saucedemo.com/inventory.html")


def test_negative_invalid_password(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "standard_user")
    page.fill("#password", "wrong_password")
    page.click("input[type='submit']")
    expect(page.locator(".error-message-container")).to_contain_text("Epic sadface: Username and password do not match any user in this service")


def test_negative_empty_fields(page):
    page.goto(BASE_URL)
    page.click("input[type='submit']")
    expect(page.locator(".error-message-container")).to_contain_text("Epic sadface: Username is required")


def test_boundary_empty_username(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "   ")
    page.fill("#password", "secret_sauce")
    page.click("input[type='submit']")
    expect(page.locator(".error-message-container")).to_contain_text("Epic sadface: Username is required")


def test_edge_case_double_click_login(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "standard_user")
    page.fill("#password", "secret_sauce")
    page.dblclick("input[type='submit']")
    expect(page).to_have_url("https://www.saucedemo.com/inventory.html")


def test_negative_locked_out_user(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "locked_out_user")
    page.fill("#password", "secret_sauce")
    page.click("input[type='submit']")
    expect(page.locator(".error-message-container")).to_contain_text("Epic sadface: Sorry, this user has been locked out.")


def test_boundary_max_length_username(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "a" * 256)
    page.fill("#password", "secret_sauce")
    page.click("input[type='submit']")
    expect(page.locator(".error-message-container")).to_contain_text("Epic sadface: Username and password do not match any user in this service")