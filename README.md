# Hotel Management System

Welcome to the **Hotel Management System** — an easy-to-use digital platform that helps hotels and restaurants manage table orders, kitchen preparation, waiter service, and billing in real time.

---

## How It Works

### 1. For Guests (Table Ordering)
- Guests scan the **QR code** on their table using their phone camera.
- They can browse the menu, place an order, call a waiter with one tap, and view or pay their bill.

### 2. For the Kitchen (`/kitchen/`)
- As soon as a guest places an order, it **appears instantly** on the Kitchen screen with a sound alert.
- Kitchen staff can mark orders as **Accepted**, **Ready**, or **Completed**.

### 3. For Waiters (`/waiter/`)
- Waiters see live notifications whenever a table requests service or an order is ready to be served.

### 4. For Managers & Admins (`/admin-panel/`)
- Managers can view daily sales and analytics, manage tables, print QR codes for tables, and download order reports.
- **Default Login:** Username `admin` | Password `admin123`

### 5. Email Verification (OTP)
- Staff can verify their email address using a **6-digit code (OTP)** sent straight to their inbox.

### 6. Smooth Offline Handling
- If the internet drops, the system shows a friendly **Connection Lost** screen, keeps track of when you're back online, and makes sure orders or payments are never accidentally sent twice.

### 7. Expo / Demo Reset (`/expo/reset/`)
- Presenting at an event or expo? Use the **Expo Reset** page to clear test orders and start fresh for the next visitor.

---

## Technologies Used (Explained Simply)

| Technology | What It Does (In Simple Terms) |
| :--- | :--- |
| **Python & Django** | The "brain" of the system. It handles logins, orders, security, and connects everything together. |
| **Django Channels (WebSockets)** | Enables **instant live updates** — when a guest orders food, the kitchen sees it right away without refreshing the page. |
| **HTML, CSS & Tailwind CSS** | Builds the visual screens, buttons, and animations so the app looks clean and works smoothly on both phones and computers. |
| **JavaScript** | Makes the pages interactive (like sending OTP codes, checking internet status, and updating buttons live). |
| **SQLite Database** | Acts like a digital filing cabinet that safely stores all menus, orders, tables, and user accounts. |
| **Gmail SMTP** | Connects to Gmail to send **6-digit OTP verification codes** and order receipts to users' inboxes. |
| **QR Code Generator** | Automatically creates scannable QR codes for every restaurant table. |
| **Cloudflare Tunnel** | Safely shares the locally running app over a public internet link for easy testing and live demos. |
