#!/usr/bin/env python3
"""
ServiceNow Ticket Monitoring Daemon
A production-ready script for continuous ticket status monitoring.
"""

import os
import sys
import time
import signal
import logging
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('servicenow_monitor.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

# Global flag for graceful shutdown
running = True

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully"""
    global running
    logger.info(f"Received signal {signum}, shutting down gracefully...")
    running = False

def main():
    """Main monitoring loop"""
    
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Configuration
    check_interval = int(os.getenv("STATUS_CHECK_INTERVAL", "300"))
    dry_run = os.getenv("DRY_RUN", "false").lower() in ("1", "true", "yes", "y")
    
    logger.info("🚀 ServiceNow Ticket Monitoring Daemon Starting")
    logger.info(f"Configuration: DRY_RUN={dry_run}, CHECK_INTERVAL={check_interval}s")
    
    if dry_run:
        logger.warning("⚠️  Running in DRY_RUN mode - no real API calls or emails")
    
    try:
        # Import monitoring functions
        from main import check_and_notify_status_changes, list_monitored_tickets
        
        # Initial status check
        logger.info("Performing initial status check...")
        list_monitored_tickets()
        
        # Main monitoring loop
        cycle_count = 0
        while running:
            cycle_count += 1
            cycle_start = time.time()
            
            logger.info(f"🔄 Monitoring cycle {cycle_count} started at {datetime.now()}")
            
            try:
                # Check for status changes
                check_and_notify_status_changes()
                
                # Calculate cycle duration
                cycle_duration = time.time() - cycle_start
                logger.info(f"✅ Cycle {cycle_count} completed in {cycle_duration:.2f}s")
                
                # Sleep until next cycle
                if running:
                    sleep_time = max(0, check_interval - cycle_duration)
                    if sleep_time > 0:
                        logger.info(f"😴 Sleeping for {sleep_time:.2f}s until next cycle")
                        time.sleep(sleep_time)
                    else:
                        logger.warning("⚠️  Cycle took longer than interval, starting immediately")
                
            except Exception as e:
                logger.error(f"❌ Error in monitoring cycle {cycle_count}: {e}")
                # Continue running despite errors
                if running:
                    time.sleep(60)  # Wait a minute before retrying
        
        logger.info("🛑 Monitoring daemon stopped gracefully")
        
    except KeyboardInterrupt:
        logger.info("🛑 Monitoring stopped by user")
    except Exception as e:
        logger.error(f"💥 Fatal error: {e}")
        sys.exit(1)

def status():
    """Show current monitoring status"""
    try:
        from main import list_monitored_tickets
        print("📊 Current Monitoring Status")
        print("=" * 30)
        list_monitored_tickets()
    except Exception as e:
        print(f"Error getting status: {e}")

def add_ticket(ticket_number):
    """Add a ticket to monitoring"""
    try:
        from main import add_ticket_to_monitoring
        add_ticket_to_monitoring(ticket_number)
        print(f"✅ Added ticket {ticket_number} to monitoring")
    except Exception as e:
        print(f"Error adding ticket: {e}")

def remove_ticket(ticket_number):
    """Remove a ticket from monitoring"""
    try:
        from main import remove_ticket_from_monitoring
        remove_ticket_from_monitoring(ticket_number)
        print(f"✅ Removed ticket {ticket_number} from monitoring")
    except Exception as e:
        print(f"Error removing ticket: {e}")

def check_once():
    """Perform a single status check"""
    try:
        from main import check_and_notify_status_changes
        print("🔍 Performing status check...")
        check_and_notify_status_changes()
        print("✅ Status check completed")
    except Exception as e:
        print(f"Error during status check: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "start":
            main()
        elif command == "status":
            status()
        elif command == "add" and len(sys.argv) > 2:
            add_ticket(sys.argv[2])
        elif command == "remove" and len(sys.argv) > 2:
            remove_ticket(sys.argv[2])
        elif command == "check":
            check_once()
        elif command == "help":
            print("""
ServiceNow Monitoring Daemon Commands:

  start           Start the monitoring daemon (default)
  status          Show current monitoring status
  add <ticket>   Add a ticket to monitoring
  remove <ticket> Remove a ticket from monitoring
  check           Perform a single status check
  help            Show this help message

Examples:
  python monitor_daemon.py start
  python monitor_daemon.py status
  python monitor_daemon.py add INC0010001
  python monitor_daemon.py remove INC0010001
  python monitor_daemon.py check
            """)
        else:
            print(f"Unknown command: {command}")
            print("Use 'help' to see available commands")
    else:
        # Default: start monitoring
        main()
