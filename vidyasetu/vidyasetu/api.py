"""
API methods for Vidyasetu mobile app

WHY THIS FILE EXISTS:
====================
This file contains custom whitelisted API methods created to support the Vidyasetu
mobile application. These methods were necessary because ERPNext's native REST API
has permission restrictions that prevent Website Users from accessing their own
user data, including roles.

PROBLEM SOLVED:
===============
When Guardian users (Website Users) log in through the mobile app, the standard
ERPNext REST API endpoints return empty roles arrays even though the roles are
correctly assigned in the database. This happens because:

1. Website Users don't have permission to read User doctype via REST API
2. Child table data (like roles) requires special permissions
3. Standard frappe.client.get method doesn't return role data for Website Users

This causes login redirects to fail because the app cannot determine if a user
has the Guardian role and should be redirected to the parent dashboard.

SOLUTION:
=========
These whitelisted methods run in the backend context with proper permissions,
allowing them to:
- Access the User document directly
- Read role assignments from child tables
- Return complete user information including roles to authenticated users

NATIVE ERPNEXT vs THIS IMPLEMENTATION:
=======================================
ERPNext's native approach (guardian.py:invite_guardian):
- Only creates a Website User and sends welcome email
- Does NOT assign Guardian role automatically
- Does NOT create User Permissions
- Does NOT support password setting
- Requires multiple manual steps

This implementation provides:
- Complete user role information via API
- Support for mobile app authentication flows
- Proper role-based routing in the mobile app

USAGE:
======
These methods are called from the mobile app after successful login to:
1. Retrieve user roles for redirect logic
2. Determine if user should go to parent dashboard or admin dashboard
3. Verify Guardian role assignment

Created: November 2024
For: Vidyasetu Mobile App (vs-mobile)
Related Files:
  - /vs-mobile/src/app/admin-login.tsx (login flow)
  - /vs-mobile/src/services/parent-account.service.ts (account creation)
"""

import frappe
from frappe import _


@frappe.whitelist(allow_guest=False)
def get_current_user_roles():
    """
    Get current logged-in user's roles

    This method is whitelisted and can be called from the mobile app.
    It returns the roles for the currently authenticated user.

    Returns:
        dict: User information including roles
            - user: Email of the user
            - full_name: Full name of the user
            - user_type: System User or Website User
            - enabled: Whether user is enabled
            - roles: List of role names

    Raises:
        frappe.AuthenticationError: If user is not logged in
    """
    # Get current user from session
    email = frappe.session.user

    # Check if user is authenticated
    if email == 'Guest':
        frappe.throw(_("Authentication required"), frappe.AuthenticationError)

    try:
        # Get user document - this will work because we're getting
        # the current user's own information
        user_doc = frappe.get_doc('User', email)

        # Extract role names from child table
        # user_doc.roles is a list of role entries with .role attribute
        roles = [role.role for role in user_doc.roles if role.role]

        # Log for debugging
        frappe.logger().info(f"get_current_user_roles called for {email}, found {len(roles)} roles: {roles}")

        return {
            'user': email,
            'full_name': user_doc.full_name,
            'user_type': user_doc.user_type,
            'enabled': user_doc.enabled,
            'roles': roles,
            'message': 'Success'
        }

    except Exception as e:
        # Log the error for debugging
        frappe.log_error(
            title="Get Current User Roles Error",
            message=f"User: {email}\nError: {str(e)}\n{frappe.get_traceback()}"
        )

        # Return a more helpful error message
        frappe.throw(
            _("Failed to retrieve user roles: {0}").format(str(e)),
            frappe.PermissionError
        )


@frappe.whitelist()
def get_user_roles_by_email(email):
    """
    Get roles for a specific user by email

    This requires administrator privileges or the user must be
    requesting their own information.

    Args:
        email: Email of the user to get roles for

    Returns:
        dict: User information including roles

    Raises:
        frappe.PermissionError: If user doesn't have permission
    """
    current_user = frappe.session.user

    # Only allow admins or the user themselves
    if current_user != email and not frappe.session.user == 'Administrator':
        # Check if current user has User Manager role
        if 'System Manager' not in frappe.get_roles(current_user):
            frappe.throw(
                _("You don't have permission to view other users' roles"),
                frappe.PermissionError
            )

    try:
        user_doc = frappe.get_doc('User', email)
        roles = [role.role for role in user_doc.roles if role.role]

        return {
            'user': email,
            'full_name': user_doc.full_name,
            'user_type': user_doc.user_type,
            'enabled': user_doc.enabled,
            'roles': roles,
            'message': 'Success'
        }

    except frappe.DoesNotExistError:
        frappe.throw(_("User {0} does not exist").format(email), frappe.DoesNotExistError)
    except Exception as e:
        frappe.log_error(
            title="Get User Roles By Email Error",
            message=f"Requested user: {email}\nCurrent user: {current_user}\nError: {str(e)}\n{frappe.get_traceback()}"
        )
        frappe.throw(_("Failed to retrieve user roles: {0}").format(str(e)))
