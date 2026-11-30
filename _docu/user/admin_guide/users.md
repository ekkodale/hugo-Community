# Access Control
Access Control ensures that only authorized users have the appropriate permissions to access and manage features within the system. Administrators can manage users, configure their roles, and determine specific access rights through user groups. These controls allow for a secure and well-organized environment where permissions align with the responsibilities of each user. Configuration of the access control is located in the **Users Tab** in the **Admin Panel**

---

## Users Overview
The **Users Overview** section serves as the central hub for managing all users within the system. Administrators can perform the following tasks:

- **Deleting Users:** Remove users who no longer require access to the system, ensuring access is limited to active members.
- **Editing User Credentials:** Update user information such as email addresses or names as needed.
- **Assigning or Modifying Roles:** Change user roles to adjust their access levels and permissions within the system.

This streamlined interface allows you to efficiently maintain a secure and up-to-date user base.

![UserOverview](/_docu/user/admin_guide/screenshots/UsersOverview.png)

Possible user [roles](https://docs.openwebui.com/features/workspace/roles/) involve Administrator, Regular User, or Pending for unapproved users awaiting activation.

---

## Groups

User groups allow administrators to define and enforce role-based access control at scale. By associating users with specific groups, administrators can ensure that permissions are granted only to the right individuals, based on their responsibilities or organizational structure.

- **Customizable Permissions:** Each group can be configured with specific permissions, granting control over the access to specific system features.
- **Streamlined Management:** Assigning users to groups simplifies permission management for larger teams or organizations.

Permissions in the system determine access to critical areas such as workspaces, chats, and system features, ensuring users can interact only with the resources relevant to them. Details on possible and default configurations can be found in the [official documentation](https://docs.openwebui.com/features/workspace/permissions/).

![UserGroups](/_docu/user/admin_guide/screenshots/UserGroups.png)

Users who are not assigned to any group will inherit the default permissions, which can be configured in the Groups Overview section.

---

## Authentication with SSO

The system supports Single Sign-On (SSO) to provide seamless and secure user authentication. Users can be authenticated for Open WebUI with OAuth2 (e.g. Google, Microsoft, or OIDC) or a Trusted Header. For full details on setting up and configuring federated authentication, refer to the [Federated Authentication Support documentation](https://docs.openwebui.com/features/sso/)