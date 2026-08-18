/* HR Assistant AI - Client JavaScript Engine */

document.addEventListener('DOMContentLoaded', () => {
    // Auto-dismiss alert messages after 5 seconds
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.opacity = '0';
            alert.style.transition = 'opacity 0.5s ease';
            setTimeout(() => alert.remove(), 500);
        }, 5000);
    });

    // Initialize Chart.js if canvas elements exist
    initCharts();
});

function initCharts() {
    const ctxScore = document.getElementById('scoreDistributionChart');
    if (ctxScore && typeof Chart !== 'undefined') {
        const high = parseInt(ctxScore.dataset.high || 0);
        const med = parseInt(ctxScore.dataset.med || 0);
        const low = parseInt(ctxScore.dataset.low || 0);

        new Chart(ctxScore, {
            type: 'doughnut',
            data: {
                labels: ['High Match (80-100%)', 'Moderate Match (60-79%)', 'Low Match (<60%)'],
                datasets: [{
                    data: [high, med, low],
                    backgroundColor: ['#10b981', '#f59e0b', '#ef4444'],
                    borderColor: '#1e293b',
                    borderWidth: 3
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#94a3b8', font: { family: 'Inter', size: 12 } }
                    }
                }
            }
        });
    }

    const ctxPipeline = document.getElementById('pipelineChart');
    if (ctxPipeline && typeof Chart !== 'undefined') {
        new Chart(ctxPipeline, {
            type: 'bar',
            data: {
                labels: ['Pending', 'Under Review', 'Shortlisted', 'Selected', 'Rejected'],
                datasets: [{
                    label: 'Applications',
                    data: [
                        parseInt(ctxPipeline.dataset.pending || 0),
                        parseInt(ctxPipeline.dataset.review || 0),
                        parseInt(ctxPipeline.dataset.shortlisted || 0),
                        parseInt(ctxPipeline.dataset.selected || 0),
                        parseInt(ctxPipeline.dataset.rejected || 0)
                    ],
                    backgroundColor: ['#f59e0b', '#3b82f6', '#8b5cf6', '#10b981', '#ef4444'],
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.05)' } },
                    y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.05)' } }
                }
            }
        });
    }
}

// Print / PDF helper function for Offer Letter & Interview Questions
function printDocument(elementId) {
    const content = document.getElementById(elementId).innerHTML;
    const printWindow = window.open('', '_blank');
    printWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>HR Assistant AI Document</title>
            <style>
                body { font-family: 'Times New Roman', serif; padding: 40px; color: #000; line-height: 1.6; }
                pre { white-space: pre-wrap; font-family: inherit; font-size: 14pt; }
                .no-print { display: none; }
            </style>
        </head>
        <body>
            <div>${content}</div>
            <script>
                window.onload = function() { window.print(); window.close(); }
            </script>
        </body>
        </html>
    `);
    printWindow.document.close();
}

// Client Table Search Filter
function filterTable(inputId, tableId) {
    const input = document.getElementById(inputId);
    const filter = input.value.toLowerCase();
    const table = document.getElementById(tableId);
    const tr = table.getElementsByTagName('tr');

    for (let i = 1; i < tr.length; i++) {
        let rowMatch = false;
        const tdList = tr[i].getElementsByTagName('td');
        for (let j = 0; j < tdList.length; j++) {
            if (tdList[j]) {
                if (tdList[j].textContent.toLowerCase().indexOf(filter) > -1) {
                    rowMatch = true;
                    break;
                }
            }
        }
        tr[i].style.display = rowMatch ? '' : 'none';
    }
}
