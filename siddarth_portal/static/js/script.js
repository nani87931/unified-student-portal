// Handle application actions (approve/reject)
function handleAction(appId, action, userType) {
    if (!confirm(`Are you sure you want to ${action} this application?`)) {
        return;
    }
    
    const url = userType === 'examcell' 
        ? `/examcell/action/${appId}/${action}`
        : `/admin/action/${appId}/${action}`;
    
    fetch(url)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Remove the row from the table
                const row = document.getElementById(`app-${appId}`);
                if (row) {
                    row.remove();
                }
                alert(`Application ${action}d successfully!`);
            } else {
                alert('Error processing the request');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error processing the request');
        });
}

// Show application details in modal
function showDetails(details) {
    const modal = document.getElementById('detailsModal');
    const detailsContent = document.getElementById('detailsContent');
    
    // Parse details if it's a string
    if (typeof details === 'string') {
        details = JSON.parse(details);
    }
    
    // Build HTML for details
    let html = '<table class="details-table">';
    for (const [key, value] of Object.entries(details)) {
        html += `<tr>
            <td><strong>${key.replace(/_/g, ' ').charAt(0).toUpperCase() + key.slice(1)}:</strong></td>
            <td>${Array.isArray(value) ? value.join(', ') : value}</td>
        </tr>`;
    }
    html += '</table>';
    
    detailsContent.innerHTML = html;
    modal.style.display = 'block';
}

// Close modal when clicking on X
document.addEventListener('DOMContentLoaded', function() {
    const modal = document.getElementById('detailsModal');
    if (modal) {
        const closeBtn = modal.querySelector('.close');
        closeBtn.onclick = function() {
            modal.style.display = 'none';
        }
        
        // Close modal when clicking outside
        window.onclick = function(event) {
            if (event.target == modal) {
                modal.style.display = 'none';
            }
        }
    }
    
    // Add active class to current navigation item
    // ... continuing from previous script.js code ...

    // Add active class to current navigation item
    const currentPath = window.location.pathname;
    const navItems = document.querySelectorAll('.nav-item');
    navItems.forEach(item => {
        if (item.getAttribute('href') === currentPath) {
            item.classList.add('active');
        }
    });
    
    // Handle sidebar toggle for mobile
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebar = document.querySelector('.sidebar');
    if (sidebarToggle && sidebar) {
        sidebarToggle.addEventListener('click', function() {
            sidebar.classList.toggle('active');
        });
    }
});

// Add some CSS for the details table
const style = document.createElement('style');
style.textContent = `
    .details-table {
        width: 100%;
        border-collapse: collapse;
    }
    .details-table td {
        padding: 0.5rem;
        border-bottom: 1px solid #eee;
    }
    .details-table td:first-child {
        width: 40%;
        font-weight: 600;
        color: #555;
    }
`;
document.head.appendChild(style);