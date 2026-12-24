from datetime import datetime, timedelta, timezone
from .core import Store

def main():
    store = Store()
    try:
        tenant = store.tenant("Example Hospitality")
        venue = store.venue(tenant, "Demo Restaurant")
        table = store.table(tenant, venue, "T1", 4)
        guest = store.guest(tenant, "Demo Guest")
        start = datetime.now(timezone.utc)
        booking = store.reserve(tenant, venue, table, guest, start,
                                start + timedelta(hours=2), 2)
        print("Confirmed:", booking)
        print("Reservations:", store.reservations(tenant, venue))
    finally:
        store.close()

if __name__ == "__main__":
    main()
