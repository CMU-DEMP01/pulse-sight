// Dashboard JavaScript functionality

// Global variables
let currentJobId = null;
let jobStatusInterval = null;

// Toast utility
function showToast(message, type = 'info') {
    const toastEl = document.getElementById('alertToast');
    const toastMessage = document.getElementById('toastMessage');
    if (!toastEl || !toastMessage) {
        console.warn("Toast element missing in DOM");
        return;
    }

    // Set message
    toastMessage.textContent = message;

    // Update icon and color if available
    const toastHeaderIcon = toastEl.querySelector('.toast-header i');
    if (toastHeaderIcon) {
        toastHeaderIcon.className = `fas me-2 ${getToastIcon(type)} ${getToastColor(type)}`;
    }

    // Show toast
    if (bootstrap?.Toast) {
        const toast = new bootstrap.Toast(toastEl);
        toast.show();
    }
}

function getToastIcon(type) {
    switch(type) {
        case 'success': return 'fa-check-circle';
        case 'error': return 'fa-exclamation-circle';
        case 'warning': return 'fa-exclamation-triangle';
        default: return 'fa-info-circle';
    }
}

function getToastColor(type) {
    switch(type) {
        case 'success': return 'text-success';
        case 'error': return 'text-danger';
        case 'warning': return 'text-warning';
        default: return 'text-primary';
    }
}

// Scraping functionality
function startScraping() {
    const form = document.getElementById('scrapingForm');
    if (!form) return;

    const formData = new FormData(form);

    const data = {
        search_query: formData.get('search_query') || '',
        search_type: formData.get('search_type') || '',
        max_tweets: parseInt(formData.get('max_tweets')) || 0
    };
    // include headless flag
    data.headless = !!(document.getElementById('headlessMode') && document.getElementById('headlessMode').checked);

    // Validate form
    if (!data.search_query.trim()) {
        showToast('Please enter a search query', 'error');
        return;
    }

    // Show loading state
    const submitBtn = document.querySelector('#scrapingModal .btn-primary');
    const originalText = submitBtn ? submitBtn.innerHTML : '';
    if (submitBtn) {
        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Starting...';
        submitBtn.disabled = true;
        // set active search icon in modal
        const searchIcon = document.getElementById('searchIcon');
        if (searchIcon) searchIcon.classList.add('search-icon-active');
        // show headless tick if checked
        const headlessCheckbox = document.getElementById('headlessMode');
        const headlessTick = document.getElementById('headlessTick');
        if (headlessCheckbox && headlessCheckbox.checked && headlessTick) {
            headlessTick.classList.remove('d-none');
        } else if (headlessTick) {
            headlessTick.classList.add('d-none');
        }
    }

    // Send request
    fetch('/start_scraping', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    })
    .then(async response => {
        if (!response.ok) throw new Error("Bad response");
        return response.json();
    })
    .then(data => {
        if (data.success) {
            showToast('Scraping job started successfully!', 'success');
            currentJobId = data.job_id;

            // Close modal safely
            const modalEl = document.getElementById('scrapingModal');
            if (modalEl && bootstrap?.Modal) {
                const modal = bootstrap.Modal.getInstance(modalEl);
                if (modal) modal.hide();
            }

            // Start monitoring job status
            startJobStatusMonitoring();

            // Reset form
            form.reset();
        } else {
            showToast(data.error || 'Failed to start scraping job', 'error');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast('Network error occurred', 'error');
    })
    .finally(() => {
        if (submitBtn) {
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = false;
            // remove active search icon (monitoring will keep server-side state)
            const searchIcon = document.getElementById('searchIcon');
            if (searchIcon) searchIcon.classList.remove('search-icon-active');
        }
    });
}

// Job status monitoring
function startJobStatusMonitoring() {
    if (jobStatusInterval) clearInterval(jobStatusInterval);
    jobStatusInterval = setInterval(checkJobStatus, 1500);
    console.log('Started job status monitoring for job ID:', currentJobId);
}

function stopJobStatusMonitoring() {
    if (jobStatusInterval) {
        clearInterval(jobStatusInterval);
        jobStatusInterval = null;
    }
}

function checkJobStatus() {
    if (!currentJobId) return;
    console.log('Checking job status for job ID:', currentJobId);

    fetch(`/job_status/${currentJobId}`)
        .then(async response => {
            if (!response.ok) throw new Error("Bad response from job_status");
            return response.json();
        })
        .then(data => {
            console.log('Job status data:', data);
            if (!data || !data.status) {
                console.warn("Invalid job status data:", data);
                return;
            }
            updateJobStatusDisplay(data);
            // keep the start icon/spinner active while running
            const startIcon = document.getElementById('searchIcon');
            if (data.status === 'running' && startIcon) {
                startIcon.classList.add('search-icon-active');
            } else if (startIcon) {
                startIcon.classList.remove('search-icon-active');
            }
            if (['completed', 'failed'].includes(data.status)) {
                stopJobStatusMonitoring();
                currentJobId = null;

                if (data.status === 'completed') {
                    showToast(`Scraping completed! Found ${data.total_tweets ?? 0} tweets.`, 'success');
                    // Fetch the latest tweets and update Recent Tweets block without full reload
                    refreshRecentTweets().catch(err => {
                        console.error('Failed to refresh recent tweets:', err);
                        // Fallback: full reload
                        setTimeout(() => location.reload(), 1500);
                    });
                } else {
                    showToast(`Scraping failed: ${data.error_message || 'Unknown error'}`, 'error');
                }
            }
        })
        .catch(error => {
            console.error('Error checking job status:', error);
        });
}

function updateJobStatusDisplay(jobData) {
    const jobsList = document.getElementById('jobsList');
    if (!jobsList) return;

    const existingJob = jobsList.querySelector(`[data-job-id="${jobData.id}"]`);

    if (existingJob) {
        updateJobCard(existingJob, jobData);
    } else {
        const jobCard = createJobCard(jobData);
        jobsList.insertBefore(jobCard, jobsList.firstChild);
    }
}

function createJobCard(jobData) {
    const div = document.createElement('div');
    div.setAttribute('data-job-id', jobData.id);
    div.className = `d-flex align-items-center mb-3 p-2 rounded border-start border-3 ${getJobStatusClass(jobData.status)}`;

    div.innerHTML = `
        <div class="flex-grow-1">
            <div class="fw-bold">${jobData.search_query}</div>
            <small class="text-muted">
                ${jobData.search_type ? jobData.search_type.charAt(0).toUpperCase() + jobData.search_type.slice(1) : ''} • 
                ${jobData.created_at ? new Date(jobData.created_at).toLocaleString() : ''}
            </small>
            <div class="status-text mt-1">
                ${getJobStatusText(jobData)}
            </div>
        </div>
    `;
    // Add headless badge if the job is running in headless mode
    if (jobData.headless) {
        const hg = document.createElement('div');
        hg.className = 'mt-2';
        hg.innerHTML = `<span class="badge bg-secondary"><i class="fas fa-mask me-1"></i>Headless</span>`;
        div.querySelector('.flex-grow-1').appendChild(hg);
    }

    return div;
}

function updateJobCard(jobCard, jobData) {
    jobCard.className = `d-flex align-items-center mb-3 p-2 rounded border-start border-3 ${getJobStatusClass(jobData.status)}`;
    const statusText = jobCard.querySelector('.status-text');
    if (statusText) statusText.innerHTML = getJobStatusText(jobData);
}

// Replace Recent Tweets block with newest tweets from server
async function refreshRecentTweets() {
    const resp = await fetch('/search_tweets?per_page=50&page=1');
    if (!resp.ok) throw new Error('Failed to fetch recent tweets');
    const payload = await resp.json();
    const tweets = payload.tweets || [];
    const container = document.getElementById('tweetsContainer');
    if (!container) return;

    // Render a compact tweet card for each tweet
    container.innerHTML = '';
    if (tweets.length === 0) {
        container.innerHTML = `<div class="text-center py-5">
            <i class="fas fa-twitter fa-3x text-muted mb-3"></i>
            <h5 class="text-muted">No tweets found</h5>
            <p class="text-muted">Start a new scraping job to collect data</p>
        </div>`;
        return;
    }

    tweets.forEach(tweet => {
        const div = document.createElement('div');
        div.className = 'tweet-card mb-3 p-3 border rounded cursor-pointer';
        div.setAttribute('onclick', `showTweetDetail(${tweet.id})`);

        const profileImg = tweet.profile_img ?
            `<img src="${tweet.profile_img}" class="rounded-circle me-3" width="48" height="48" alt="Profile">` :
            `<div class="rounded-circle me-3 bg-secondary d-flex align-items-center justify-content-center" style="width: 48px; height: 48px;"><i class="fas fa-user text-white"></i></div>`;

        const verifiedBadge = tweet.verified ? `<i class="fas fa-check-circle text-primary me-2"></i>` : '';

        div.innerHTML = `
            <div class="d-flex">
                ${profileImg}
                <div class="flex-grow-1">
                    <div class="d-flex align-items-center mb-1">
                        <strong class="me-2">${escapeHtml(tweet.user)}</strong>
                        ${verifiedBadge}
                        <span class="text-muted">${escapeHtml(tweet.handle)}</span>
                        <span class="text-muted ms-auto">${tweet.date_time ? new Date(tweet.date_time).toLocaleString() : ''}</span>
                    </div>
                    <p class="mb-2">${escapeHtml(tweet.content ? tweet.content.substring(0, 200) : '')}${tweet.content && tweet.content.length > 200 ? '...' : ''}</p>
                    <div class="d-flex align-items-center text-muted small">
                        <span class="me-3"><i class="fas fa-reply me-1"></i>${tweet.reply_cnt || 0}</span>
                        <span class="me-3"><i class="fas fa-retweet me-1"></i>${tweet.retweet_cnt || 0}</span>
                        <span class="me-3"><i class="fas fa-heart me-1"></i>${tweet.like_cnt || 0}</span>
                    </div>
                </div>
            </div>`;

        container.appendChild(div);
    });
}

// Simple HTML escape to avoid injecting server data raw
function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/[&<>"']/g, function (c) {
        return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
}

// Cancel a running or pending job
function cancelJob(jobId) {
    fetch(`/cancel_job/${jobId}`, { method: 'POST' })
        .then(async resp => {
            if (!resp.ok) throw new Error("Cancel failed");
            return resp.json();
        })
        .then(data => {
            if (data.success) {
                showToast('Cancel requested', 'warning');
                const card = document.querySelector(`[data-job-id="${jobId}"]`);
                if (card) {
                    const st = card.querySelector('.status-text');
                    if (st) st.innerHTML = `<div class="text-warning"><i class="fas fa-clock me-1"></i>Cancel requested</div>`;
                }
            } else {
                showToast(data.error || 'Failed to cancel job', 'error');
            }
        })
        .catch(err => {
            console.error('Cancel error', err);
            showToast('Network error when cancelling', 'error');
        });
}

// Delete a non-running job
function deleteJob(jobId) {
    fetch(`/delete_job/${jobId}`, { method: 'DELETE' })
        .then(async resp => {
            if (!resp.ok) throw new Error("Delete failed");
            return resp.json();
        })
        .then(data => {
            if (data.success) {
                showToast('Job deleted', 'success');
                const card = document.querySelector(`[data-job-id="${jobId}"]`);
                if (card) card.remove();
            } else {
                showToast(data.error || 'Failed to delete job', 'error');
            }
        })
        .catch(err => {
            console.error('Delete error', err);
            showToast('Network error when deleting', 'error');
        });
}

function getJobStatusClass(status) {
    switch(status) {
        case 'completed': return 'border-success bg-success bg-opacity-10';
        case 'failed': return 'border-danger bg-danger bg-opacity-10';
        case 'running': return 'border-warning bg-warning bg-opacity-10';
        default: return 'border-secondary bg-light';
    }
}

function getJobStatusText(jobData) {
    switch(jobData.status) {
        case 'completed':
            return `<div class="text-success">
                <i class="fas fa-check-circle me-1"></i>
                ${jobData.total_tweets ?? 0} tweets
            </div>`;
        case 'failed':
            return `<div class="text-danger">
                <i class="fas fa-exclamation-circle me-1"></i>
                ${jobData.error_message ? jobData.error_message.substring(0, 50) + '...' : 'Failed'}
            </div>`;
        case 'running':
            return `<div class="text-warning">
                <i class="fas fa-spinner fa-spin me-1"></i>
                ${jobData.progress ?? 0} tweets scraped
            </div>`;
        default:
            return `<div class="text-secondary">
                <i class="fas fa-clock me-1"></i>
                Pending
            </div>`;
    }
}

// Analytics functionality
function updateAnalytics() {
    fetch('/analytics_data')
        .then(async response => {
            if (!response.ok) throw new Error("Analytics fetch failed");
            return response.json();
        })
        .then(data => {
            updateAnalyticsCards(data);
            updateCharts?.(data); // Safe optional call
        })
        .catch(error => {
            console.error('Error fetching analytics:', error);
            showToast('Failed to load analytics data', 'error');
        });
}

function updateAnalyticsCards(data) {
    const cardsContainer = document.getElementById('analyticsCards');
    if (!cardsContainer) return;

    cardsContainer.innerHTML = `
        <div class="col-md-3 mb-3">
            <div class="analytics-card">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <div class="analytics-value">${(data.total_tweets ?? 0).toLocaleString()}</div>
                        <div class="analytics-label">Total Tweets</div>
                    </div>
                    <div class="analytics-icon"><i class="fas fa-twitter"></i></div>
                </div>
            </div>
        </div>
        <div class="col-md-3 mb-3">
            <div class="analytics-card">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <div class="analytics-value">${(data.total_engagement ?? 0).toLocaleString()}</div>
                        <div class="analytics-label">Total Engagement</div>
                    </div>
                    <div class="analytics-icon"><i class="fas fa-heart"></i></div>
                </div>
            </div>
        </div>
        <div class="col-md-3 mb-3">
            <div class="analytics-card">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <div class="analytics-value">${Math.round(data.avg_likes ?? 0)}</div>
                        <div class="analytics-label">Avg Likes</div>
                    </div>
                    <div class="analytics-icon"><i class="fas fa-thumbs-up"></i></div>
                </div>
            </div>
        </div>
        <div class="col-md-3 mb-3">
            <div class="analytics-card">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <div class="analytics-value">${Math.round(data.avg_retweets ?? 0)}</div>
                        <div class="analytics-label">Avg Retweets</div>
                    </div>
                    <div class="analytics-icon"><i class="fas fa-retweet"></i></div>
                </div>
            </div>
        </div>
    `;
}

// Initialize tooltips and other Bootstrap components
document.addEventListener('DOMContentLoaded', function() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(el => new bootstrap.Tooltip(el));
});

// Cleanup on page unload
window.addEventListener('beforeunload', stopJobStatusMonitoring);
