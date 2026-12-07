"""Settings the sync layer reads when the till starts."""

# Queue
# The most changes the queue holds; past it the waiter is asked to reconnect before changing more.
QUEUE_LIMIT = 500
# Where the queue is kept between launches.
QUEUE_STORAGE_KEY = "sync.queue.v1"

# Badge
# The badge on the till shows this number and above as "99+".
BADGE_CAP = 99

# Sync service
SYNC_API_URL = "https://sync.till-app.example/v1"
SYNC_API_KEY = "till-sync-test"
