// Charts functionality for the social media monitoring tool

let tweetsChart = null;
let engagementChart = null;
let hashtagsChart = null;
let sentimentChart = null;

// Chart.js default configuration
Chart.defaults.font.family = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
Chart.defaults.font.size = 12;
Chart.defaults.plugins.legend.display = true;
Chart.defaults.plugins.legend.position = 'bottom';

// Color palette
const colors = {
    primary: '#1da1f2',
    success: '#28a745',
    danger: '#e0245e',
    warning: '#ffad1f',
    info: '#17a2b8',
    secondary: '#6c757d',
    light: '#f8f9fa',
    dark: '#343a40'
};

// Initialize all charts
function initializeCharts() {
    initializeTweetsChart();
    initializeEngagementChart();
    initializeHashtagsChart();
    initializeSentimentChart();
}

// Tweets over time chart
function initializeTweetsChart() {
    const ctx = document.getElementById('tweetsChart');
    if (!ctx) return;
    
    tweetsChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Tweets',
                data: [],
                borderColor: colors.primary,
                backgroundColor: colors.primary + '20',
                borderWidth: 2,
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    grid: {
                        color: 'rgba(0,0,0,0.1)'
                    }
                },
                x: {
                    grid: {
                        color: 'rgba(0,0,0,0.1)'
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    backgroundColor: 'rgba(0,0,0,0.8)',
                    titleColor: 'white',
                    bodyColor: 'white',
                    borderColor: colors.primary,
                    borderWidth: 1
                }
            }
        }
    });
}

// Engagement over time chart
function initializeEngagementChart() {
    const ctx = document.getElementById('engagementChart');
    if (!ctx) return;
    
    engagementChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: [],
            datasets: [{
                label: 'Engagement',
                data: [],
                backgroundColor: colors.success + '80',
                borderColor: colors.success,
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    grid: {
                        color: 'rgba(0,0,0,0.1)'
                    }
                },
                x: {
                    grid: {
                        color: 'rgba(0,0,0,0.1)'
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    backgroundColor: 'rgba(0,0,0,0.8)',
                    titleColor: 'white',
                    bodyColor: 'white',
                    borderColor: colors.success,
                    borderWidth: 1
                }
            }
        }
    });
}

// Top hashtags chart
function initializeHashtagsChart() {
    const ctx = document.getElementById('hashtagsChart');
    if (!ctx) return;
    
    hashtagsChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: [
                    colors.primary,
                    colors.success,
                    colors.warning,
                    colors.danger,
                    colors.info,
                    colors.secondary
                ],
                borderWidth: 2,
                borderColor: '#fff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 20,
                        usePointStyle: true
                    }
                },
                tooltip: {
                    backgroundColor: 'rgba(0,0,0,0.8)',
                    titleColor: 'white',
                    bodyColor: 'white',
                    borderColor: colors.primary,
                    borderWidth: 1,
                    callbacks: {
                        label: function(context) {
                            return context.label + ': ' + context.parsed + ' mentions';
                        }
                    }
                }
            }
        }
    });
}

// Sentiment distribution chart
function initializeSentimentChart() {
    const ctx = document.getElementById('sentimentChart');
    if (!ctx) return;
    
    sentimentChart = new Chart(ctx, {
        type: 'pie',
        data: {
            labels: ['Positive', 'Neutral', 'Negative'],
            datasets: [{
                data: [0, 0, 0],
                backgroundColor: [
                    colors.success,
                    colors.secondary,
                    colors.danger
                ],
                borderWidth: 2,
                borderColor: '#fff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 20,
                        usePointStyle: true
                    }
                },
                tooltip: {
                    backgroundColor: 'rgba(0,0,0,0.8)',
                    titleColor: 'white',
                    bodyColor: 'white',
                    borderColor: colors.primary,
                    borderWidth: 1,
                    callbacks: {
                        label: function(context) {
                            const total = context.dataset.data.reduce((a, b) => a + b, 0);
                            const percentage = ((context.parsed / total) * 100).toFixed(1);
                            return context.label + ': ' + context.parsed + ' (' + percentage + '%)';
                        }
                    }
                }
            }
        }
    });
}

// Update all charts with new data
function updateCharts(data) {
    updateTweetsChart(data.tweets_over_time);
    updateEngagementChart(data.engagement_over_time);
    updateHashtagsChart(data.top_hashtags);
    updateSentimentChart(data.sentiment_distribution);
}

// Update tweets over time chart
function updateTweetsChart(data) {
    if (!tweetsChart || !data) return;
    
    const labels = data.map(item => {
        const date = new Date(item.date);
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    });
    const counts = data.map(item => item.count);
    
    tweetsChart.data.labels = labels;
    tweetsChart.data.datasets[0].data = counts;
    tweetsChart.update('none');
}

// Update engagement over time chart
function updateEngagementChart(data) {
    if (!engagementChart || !data) return;
    
    const labels = data.map(item => {
        const date = new Date(item.date);
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    });
    const engagement = data.map(item => item.engagement);
    
    engagementChart.data.labels = labels;
    engagementChart.data.datasets[0].data = engagement;
    engagementChart.update('none');
}

// Update hashtags chart
function updateHashtagsChart(data) {
    if (!hashtagsChart || !data) return;
    
    const topHashtags = data.slice(0, 6); // Show top 6 hashtags
    const labels = topHashtags.map(item => item.tag);
    const counts = topHashtags.map(item => item.count);
    
    hashtagsChart.data.labels = labels;
    hashtagsChart.data.datasets[0].data = counts;
    hashtagsChart.update('none');
}

// Update sentiment chart
function updateSentimentChart(data) {
    if (!sentimentChart || !data) return;
    
    const sentimentData = [
        data.positive || 0,
        data.neutral || 0,
        data.negative || 0
    ];
    
    sentimentChart.data.datasets[0].data = sentimentData;
    sentimentChart.update('none');
}

// Utility function to format numbers
function formatNumber(num) {
    if (num >= 1000000) {
        return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
}

// Utility function to generate random colors
function generateColors(count) {
    const baseColors = [
        colors.primary,
        colors.success,
        colors.warning,
        colors.danger,
        colors.info,
        colors.secondary
    ];
    
    const generatedColors = [];
    for (let i = 0; i < count; i++) {
        if (i < baseColors.length) {
            generatedColors.push(baseColors[i]);
        } else {
            // Generate additional colors if needed
            const hue = (i * 137.5) % 360; // Golden angle approximation
            generatedColors.push(`hsl(${hue}, 70%, 50%)`);
        }
    }
    
    return generatedColors;
}

// Responsive chart handling
function handleChartResize() {
    if (tweetsChart) tweetsChart.resize();
    if (engagementChart) engagementChart.resize();
    if (hashtagsChart) hashtagsChart.resize();
    if (sentimentChart) sentimentChart.resize();
}

// Add resize listener
window.addEventListener('resize', handleChartResize);

// Animation functions for chart updates
function animateChart(chart, duration = 750) {
    if (chart) {
        chart.update('active');
    }
}

// Chart theme management
function setChartTheme(isDark = false) {
    const textColor = isDark ? '#ffffff' : '#333333';
    const gridColor = isDark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.1)';
    
    Chart.defaults.color = textColor;
    Chart.defaults.scale.grid.color = gridColor;
    
    // Update existing charts if they exist
    [tweetsChart, engagementChart, hashtagsChart, sentimentChart].forEach(chart => {
        if (chart) {
            chart.options.scales.x.grid.color = gridColor;
            chart.options.scales.y.grid.color = gridColor;
            chart.update('none');
        }
    });
}

// Export chart as image
function exportChart(chartInstance, filename) {
    if (!chartInstance) return;
    
    const url = chartInstance.toBase64Image();
    const link = document.createElement('a');
    link.download = filename || 'chart.png';
    link.href = url;
    link.click();
}

// Cleanup function
function destroyCharts() {
    [tweetsChart, engagementChart, hashtagsChart, sentimentChart].forEach(chart => {
        if (chart) {
            chart.destroy();
        }
    });
}
