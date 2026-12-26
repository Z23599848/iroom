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
        end = start + timedelta(hours=2)
        booking = store.reserve(tenant, venue, table, guest, start, end, 2)
        print("Confirmed:", booking)
        print("Reservations:", store.reservations(tenant, venue))
        t2 = store.table(tenant, venue, "T2", 4)
        available = store.find_available_tables(tenant, venue, start, end, 2)
        print("Available tables:", [row["label"] for row in available])
        wait_guest = store.guest(tenant, "Waitlist Demo Guest")
        wait_id = store.add_to_waitlist(tenant, venue, wait_guest, start, end, 3)
        matches = store.match_waitlist(tenant, venue, start, end, 4)
        promoted = store.promote_waitlist_entry(tenant, venue, wait_id, t2)
        print("Waitlist matched:", len(matches), "promoted reservation:", promoted)
        print("Summary:", store.summarize_reservations(tenant, venue))
    finally:
        store.close()

if __name__ == "__main__":
    main()
