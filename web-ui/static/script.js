document.addEventListener("DOMContentLoaded", () => {
    const backendUrl = "http://localhost:5000";  // for docker network, OR use "http://localhost:5000" for local
    const messageDiv = document.getElementById("message");

    const loginForm = document.getElementById("loginForm");
    const signupForm = document.getElementById("signupForm");
    const welcomeUser = document.getElementById("welcomeUser");
    const logoutBtn = document.getElementById("logoutBtn");

    // 🎯 Login page
    if (loginForm) {
        loginForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const username = document.getElementById("loginUsername").value;
            const password = document.getElementById("loginPassword").value;

            try {
                const res = await fetch(`${backendUrl}/login`, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({ username, password })
                });
                const data = await res.json();
                if (res.ok) {
                    messageDiv.style.color = "green";
                    messageDiv.innerText = "✅ Login successful!";
                    localStorage.setItem("token", data.token);
                    localStorage.setItem("username", username);
                    setTimeout(() => window.location.href = "welcome.html", 1000);
                } else {
                    messageDiv.style.color = "red";
                    messageDiv.innerText = data.message || "❌ Login failed.";
                }
            } catch (err) {
                messageDiv.style.color = "red";
                messageDiv.innerText = "❌ Server error.";
            }
        });
    }

    // 🎯 Signup page
    if (signupForm) {
        signupForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const username = document.getElementById("signupUsername").value;
            const password = document.getElementById("signupPassword").value;

            try {
                const res = await fetch(`${backendUrl}/signup`, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({ username, password })
                });
                const data = await res.json();
                if (res.ok) {
                    messageDiv.style.color = "green";
                    messageDiv.innerText = "✅ Signup successful!";
                } else {
                    messageDiv.style.color = "red";
                    messageDiv.innerText = data.message || "❌ Signup failed.";
                }
            } catch (err) {
                messageDiv.style.color = "red";
                messageDiv.innerText = "❌ Server error.";
            }
        });
    }

    // 🎯 Welcome page
    if (welcomeUser) {
        const username = localStorage.getItem("username");
        const token = localStorage.getItem("token");

        if (!token) {
            // Not logged in → redirect to login
            window.location.href = "index.html";
        } else {
            welcomeUser.innerText = `🎉 Welcome, ${username}!`;
        }
    }

    // 🎯 Logout button on welcome page
    if (logoutBtn) {
        logoutBtn.addEventListener("click", () => {
            localStorage.removeItem("token");
            localStorage.removeItem("username");
            window.location.href = "index.html";
        });
    }
});
