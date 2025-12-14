#!/usr/bin/env python3
import yfinance as yf
import pandas as pd
from rich.console import Console, Group
from rich.table import Table
from rich.panel import Panel
from datetime import datetime
from collections import deque
import os
import numpy as np
import time
import warnings
# --- NEW IMPORT ---
import threading
import pickle
from tvDatafeed import TvDatafeed, Interval
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Suppress warnings
warnings.filterwarnings("ignore", category=FutureWarning)

# Global view state
current_view = 'portfolio'
running = True
PRICE_CACHE_FILE = 'price_cache.pkl'
original_terminal_settings = None
tc = None  # Will be initialized lazily when needed

def get_tefas_crawler():
    """Lazy initialization of TEFAS crawler to avoid startup issues"""
    global tc
    if tc is None:
        try:
            import tefas as tf
            tc = tf.Crawler()
        except Exception as e:
            CONSOLE.print(f"[yellow]Warning: Could not initialize TEFAS crawler: {e}[/yellow]")
            tc = None
    return tc

# Global view state
current_view = 'portfolio'
running = True
PRICE_CACHE_FILE = 'price_cache.pkl'
original_terminal_settings = None

def keyboard_listener():
    """Non-blocking keyboard listener using select (Unix-only)."""
    global current_view, running, original_terminal_settings
    import sys
    import select

    # Set stdin to non-blocking mode
    import fcntl
    import os

    try:
        import termios
        import tty
        # Save original settings globally before changing
        original_terminal_settings = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
    except:
        pass

    while running:
        try:
            # Check if there's input available (non-blocking)
            if select.select([sys.stdin], [], [], 0.1)[0]:
                key = sys.stdin.read(1).lower()

                if key == 'p':
                    current_view = 'portfolio'
                elif key == 't':
                    current_view = 'transactions'
                elif key == 'c':
                    current_view = 'closed'
                elif key == 'a':
                    current_view = 'add'
                elif key == 'r':
                    current_view = 'refresh_cache'
                elif key == 'q' or key == '\x03':  # q or Ctrl+C
                    running = False
                    break
        except (EOFError, KeyboardInterrupt):
            running = False
            break
        except Exception:
            pass

    # Restore terminal settings
    if original_terminal_settings:
        try:
            import termios
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, original_terminal_settings)
        except:
            pass

# --- 1. CONFIGURATION & SETUP ---
CONSOLE = Console()
TRANSACTIONS_FILE = 'transactions.csv'
COLOR_UP = "[bold green]"
COLOR_DOWN = "[bold red]"
COLOR_NEUTRAL = "[bold white]"

# --- S3 CONFIGURATION ---
# Set these via environment variables or modify directly
S3_ENABLED = os.getenv('S3_ENABLED', 'false').lower() in ('true', 'yes', '1')
S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', 'your-bucket-name')
S3_FILE_KEY = os.getenv('S3_FILE_KEY', 'transactions.csv')
S3_REGION = os.getenv('S3_REGION', 'us-east-1')
# AWS credentials should be configured via ~/.aws/credentials or environment variables
# AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY

# --- 2. DATA UTILITIES (Loading/Saving) ---

def get_s3_client():
    """Creates and returns an S3 client."""
    try:
        s3_client = boto3.client(
            's3',
            region_name=S3_REGION
        )
        return s3_client
    except Exception as e:
        CONSOLE.print(f"[bold red]Error creating S3 client: {str(e)}[/bold red]")
        return None

def download_from_s3(local_file_path=None):
    """
    Downloads the transactions file from S3 bucket.
    
    Args:
        local_file_path: Optional local path to save the file. 
                        If None, uses TRANSACTIONS_FILE.
    
    Returns:
        bool: True if successful, False otherwise
    """
    if not S3_ENABLED:
        return False
    
    if local_file_path is None:
        local_file_path = TRANSACTIONS_FILE
    
    try:
        s3_client = get_s3_client()
        if s3_client is None:
            return False
        
        CONSOLE.print(f"[bold yellow]Downloading {S3_FILE_KEY} from S3 bucket {S3_BUCKET_NAME}...[/bold yellow]")
        s3_client.download_file(S3_BUCKET_NAME, S3_FILE_KEY, local_file_path)
        CONSOLE.print(f"[bold green]Successfully downloaded transactions from S3[/bold green]")
        return True
    
    except NoCredentialsError:
        CONSOLE.print("[bold red]AWS credentials not found. Please configure AWS credentials.[/bold red]")
        return False
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == '404':
            CONSOLE.print(f"[bold red]File {S3_FILE_KEY} not found in bucket {S3_BUCKET_NAME}[/bold red]")
        else:
            CONSOLE.print(f"[bold red]Error downloading from S3: {str(e)}[/bold red]")
        return False
    except Exception as e:
        CONSOLE.print(f"[bold red]Unexpected error downloading from S3: {str(e)}[/bold red]")
        return False

def upload_to_s3(local_file_path=None):
    """
    Uploads the transactions file to S3 bucket.
    
    Args:
        local_file_path: Optional local path of the file to upload.
                        If None, uses TRANSACTIONS_FILE.
    
    Returns:
        bool: True if successful, False otherwise
    """
    if not S3_ENABLED:
        return False
    
    if local_file_path is None:
        local_file_path = TRANSACTIONS_FILE
    
    if not os.path.exists(local_file_path):
        CONSOLE.print(f"[bold red]Local file {local_file_path} not found[/bold red]")
        return False
    
    try:
        s3_client = get_s3_client()
        if s3_client is None:
            return False
        
        CONSOLE.print(f"[bold yellow]Uploading {local_file_path} to S3 bucket {S3_BUCKET_NAME}...[/bold yellow]")
        s3_client.upload_file(local_file_path, S3_BUCKET_NAME, S3_FILE_KEY)
        CONSOLE.print(f"[bold green]Successfully uploaded transactions to S3[/bold green]")
        return True
    
    except NoCredentialsError:
        CONSOLE.print("[bold red]AWS credentials not found. Please configure AWS credentials.[/bold red]")
        return False
    except ClientError as e:
        CONSOLE.print(f"[bold red]Error uploading to S3: {str(e)}[/bold red]")
        return False
    except Exception as e:
        CONSOLE.print(f"[bold red]Unexpected error uploading to S3: {str(e)}[/bold red]")
        return False

def read_from_s3():
    """
    Reads the transactions file directly from S3 without downloading to disk.
    
    Returns:
        pd.DataFrame: DataFrame with transaction data, or empty DataFrame on error
    """
    if not S3_ENABLED:
        return pd.DataFrame(columns=['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency', 'Notes'])
    
    try:
        s3_client = get_s3_client()
        if s3_client is None:
            return pd.DataFrame(columns=['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency', 'Notes'])
        
        CONSOLE.print(f"[bold yellow]Reading {S3_FILE_KEY} from S3 bucket {S3_BUCKET_NAME}...[/bold yellow]")
        
        # Get object from S3
        response = s3_client.get_object(Bucket=S3_BUCKET_NAME, Key=S3_FILE_KEY)
        
        # Read CSV directly from S3 response
        df = pd.read_csv(response['Body'], parse_dates=['Date'])
        CONSOLE.print(f"[bold green]Successfully read transactions from S3[/bold green]")
        
        # Process DataFrame
        df['SortOrder'] = df['Type'].apply(lambda x: 0 if x == 'BUY' else 1)
        df.sort_values(by=['Date', 'SortOrder'], inplace=True)
        df.drop(columns=['SortOrder'], inplace=True, errors='ignore')
        
        return df
    
    except NoCredentialsError:
        CONSOLE.print("[bold red]AWS credentials not found. Please configure AWS credentials.[/bold red]")
        return pd.DataFrame(columns=['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency', 'Notes'])
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchKey':
            CONSOLE.print(f"[bold red]File {S3_FILE_KEY} not found in bucket {S3_BUCKET_NAME}[/bold red]")
        else:
            CONSOLE.print(f"[bold red]Error reading from S3: {str(e)}[/bold red]")
        return pd.DataFrame(columns=['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency', 'Notes'])
    except Exception as e:
        CONSOLE.print(f"[bold red]Unexpected error reading from S3: {str(e)}[/bold red]")
        return pd.DataFrame(columns=['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency', 'Notes'])

def load_transactions():
    """
    Loads transaction data from CSV or creates an empty DataFrame.
    If S3 is enabled, tries to download from S3 first.
    """
    # Try to download from S3 if enabled
    if S3_ENABLED:
        download_from_s3()
    
    if os.path.exists(TRANSACTIONS_FILE):
        df = pd.read_csv(TRANSACTIONS_FILE, parse_dates=['Date'])
    else:
        df = pd.DataFrame(columns=['Date', 'Ticker', 'Type', 'Shares', 'Price', 'Currency', 'Notes'])

    # Ensure DataFrame is correctly sorted for FIFO processing
    df['SortOrder'] = df['Type'].apply(lambda x: 0 if x == 'BUY' else 1)
    df.sort_values(by=['Date', 'SortOrder'], inplace=True)
    df.drop(columns=['SortOrder'], inplace=True, errors='ignore')
    return df

def save_transactions(df):
    """Saves the DataFrame to the CSV file and optionally uploads to S3."""
    df.to_csv(TRANSACTIONS_FILE, index=False)
    
    # Upload to S3 if enabled
    if S3_ENABLED:
        upload_to_s3()

def load_price_cache():
    """Load cached prices from disk."""
    if os.path.exists(PRICE_CACHE_FILE):
        try:
            with open(PRICE_CACHE_FILE, 'rb') as f:
                return pickle.load(f)
        except:
            return {}
    return {}

def save_price_cache(cache):
    """Save price cache to disk."""
    try:
        with open(PRICE_CACHE_FILE, 'wb') as f:
            pickle.dump(cache, f)
    except:
        pass

def clear_price_cache():
    """Clear the price cache file."""
    try:
        if os.path.exists(PRICE_CACHE_FILE):
            os.remove(PRICE_CACHE_FILE)
            return True
        return False
    except:
        return False

# --- 3. PRICE AND EXCHANGE RATE FETCHING ---

def get_exchange_rate(from_currency, to_currency='USD'):
    """Fetches the exchange rate (1 unit of from_currency to to_currency)."""
    if from_currency == to_currency:
        return 1.0

    ticker = f"{from_currency}{to_currency}=X"

    try:
        # Fetch minute data for the current rate
        data = yf.download(ticker, period="1d", interval="1m", progress=False)

        rate = None

        # 1. Check if the DataFrame is not empty and has the 'Close' column
        if not data.empty and 'Close' in data.columns:
            latest_close = data['Close'].iloc[-1]
            if latest_close is not None:
                if isinstance(latest_close, pd.Series):
                    rate = float(latest_close.iloc[0])
                else:
                    rate = float(latest_close)

        if rate is not None:
            return rate

        # 2. FALLBACK: Try to get the previous close price using yf.Ticker()
        info = yf.Ticker(ticker).info
        fallback_rate = info.get('previousClose')

        if fallback_rate is not None:
              # CONSOLE.print(f"[bold yellow]Warning: Live rate NaN for {ticker}. Using Previous Close: ${fallback_rate:,.4f}[/bold yellow]")
              return fallback_rate

        # 3. FINAL FALLBACK: Use hardcoded rate
        # CONSOLE.print(f"[bold red]Critical: Rate not found for {ticker}. Using hardcoded fallback of 0.030 for calculation.[/bold red]")
        return 0.030

    except Exception:
        # CONSOLE.print(f"[bold red]Critical Error fetching exchange rate for {ticker}[/bold red]")
        return 0.030 # Use a fallback rate


# --- ALTIN (GOLD) PRICE FUNCTION ---
def get_altin_price(ticker):
    """
    Fetches the latest ALTIN (gold) price from TradingView/BIST in TRY.
    Uses tvDatafeed to get real-time data for ALTIN.IS ticker.
    """
    try:
        tv = TvDatafeed()  # guest mode
        
        # Check if it's weekend and adjust date
        today = datetime.now()
        today_weekday = today.weekday()  # Monday=0, Sunday=6
        
        # If it's Saturday (5) or Sunday (6), go back to last Friday
        if today_weekday == 5:  # Saturday
            days_back = 1
        elif today_weekday == 6:  # Sunday
            days_back = 2
        else:
            days_back = 0
        
        # Get data for the last few days to ensure we have the latest price
        df = tv.get_hist(
            symbol="ALTIN",
            exchange="BIST",
            interval=Interval.in_daily,
            n_bars=10  # Get last 10 days to ensure we have data
        )
        
        if df is None or df.empty:
            # CONSOLE.print(f"[bold red]Error: ALTIN data not found from TradingView.[/bold red]")
            return 0.0
        
        # Get the most recent close price
        df.index = pd.to_datetime(df.index)
        df.sort_index(inplace=True)
        latest_price = df['close'].iloc[-1]
        
        if pd.notna(latest_price):
            # CONSOLE.print(f"[dim green]Fetched ALTIN price for {ticker}: ₺{latest_price:,.2f}[/dim green]")
            return float(latest_price)
            
    except Exception as e:
        # CONSOLE.print(f"[bold red]Error fetching ALTIN price: {e}[/bold red]")
        pass
    
    return 0.0


# --- NEW TEFAS PRICE FUNCTION ---
def get_tefas_price(ticker):
    """
    Fetches the latest price (NAV) for a TEFAS fund in TRY using tefas_crawler.fetch().
    The ticker must contain the 3-letter fund code (e.g., YZG-TEFAS -> YZG).
    Handles weekends by fetching the last available weekday price.
    """
    try:
        # 1. Extract the 3-letter fund code
        fund_code = ticker.split('-')[0].upper()

        # Get today's date and check if it's a weekend
        today = datetime.now()
        today_weekday = today.weekday()  # Monday=0, Sunday=6
        
        # If it's Saturday (5) or Sunday (6), go back to last Friday
        if today_weekday == 5:  # Saturday
            days_back = 1
        elif today_weekday == 6:  # Sunday
            days_back = 2
        else:
            days_back = 0
        
        # Adjust the end date to last weekday if weekend
        end_date = (today - pd.Timedelta(days=days_back)).strftime('%Y-%m-%d')
        # Start date: go back a few more days to ensure we get data
        start_date = (today - pd.Timedelta(days=days_back + 3)).strftime('%Y-%m-%d')
        
        # 2. Call the corrected tc.fetch function
        crawler = get_tefas_crawler()
        if crawler is None:
            # CONSOLE.print(f"[bold red]Error: TEFAS crawler not available for {fund_code}.[/bold red]")
            return 0.0
        
        df = crawler.fetch(
            start=start_date,
            end=end_date,
            name=fund_code,
            columns=["code", "date", "price"]
        )

        if df.empty:
            # CONSOLE.print(f"[bold red]Error: TEFAS fund data not found for {fund_code}.[/bold red]")
            return 0.0

        # 3. Extract the price from the 'price' column of the most recent entry
        latest_price = df['price'].iloc[-1]

        if pd.notna(latest_price):
            # CONSOLE.print(f"[dim green]Fetched TEFAS price for {ticker}: ₺{latest_price:,.4f}[/dim green]")
            return latest_price

    except Exception:
        # CONSOLE.print(f"[bold red]Critical Error fetching TEFAS price for {ticker}[/bold red]")
        pass

    return 0.0

# --- MODIFIED get_current_prices FUNCTION ---
def get_current_prices(tickers):
    """
    Fetches the current price for all required tickers in their NATIVE currency.
    Uses yfinance for stocks, dedicated crawler for TEFAS funds, and TradingView for ALTIN.
    Implements caching to speed up startup.
    """
    if not tickers:
        return {}

    # Load cache
    cache = load_price_cache()
    current_time = time.time()
    price_data = {}
    yf_tickers = []

    # 1. Separate TEFAS and ALTIN from YF tickers and check cache
    for ticker in tickers:
        # Check cache (5 minute expiry)
        if ticker in cache and (current_time - cache[ticker]['time']) < 300:
            price_data[ticker] = cache[ticker]['price']
        elif '-TEFAS' in ticker.upper():
            price = get_tefas_price(ticker)
            price_data[ticker] = price
            cache[ticker] = {'price': price, 'time': current_time}
        elif ticker.upper() in ['ALTIN.IS', 'ALTIN', 'ALTIN.S1']:
            # Turkish gold - use TradingView data
            price = get_altin_price(ticker)
            price_data[ticker] = price
            cache[ticker] = {'price': price, 'time': current_time}
        else:
            yf_tickers.append(ticker)

    # 2. Fetch prices for remaining Yahoo Finance (YF) tickers
    if yf_tickers:
        try:
            # Fetch data for all YF tickers simultaneously
            data = yf.download(list(yf_tickers), period="1d", interval="1m", progress=False)

            for ticker in yf_tickers:
                latest_close = None

                # --- Attempt to get the latest intraday price ---
                if 'Close' in data.columns:
                    if isinstance(data['Close'], pd.DataFrame) and ticker in data['Close'].columns:
                        latest_close = data['Close'][ticker].iloc[-1]
                    elif isinstance(data['Close'], pd.Series) and len(yf_tickers) == 1:
                         latest_close = data['Close'].iloc[-1]

                # 2. Check if the latest price is valid (not NaN)
                if pd.notna(latest_close):
                    price_data[ticker] = latest_close
                    cache[ticker] = {'price': latest_close, 'time': current_time}
                else:
                    # 3. FALLBACK: Fetch the 'previousClose' using Ticker.info (Native Price)
                    try:
                        info = yf.Ticker(ticker).info
                        fallback_price = info.get('currentPrice')
                        if fallback_price is not None:
                            price_data[ticker] = fallback_price
                            cache[ticker] = {'price': fallback_price, 'time': current_time}
                            # currency_symbol = "₺" if ticker.endswith('.IS') else "$"
                            # CONSOLE.print(f"[bold yellow]Warning: Live price NaN for {ticker}. Using Previous Close: {currency_symbol}{fallback_price:,.2f} (NATIVE)[/bold yellow]")
                        else:
                            price_data[ticker] = 0.0
                    except Exception:
                        price_data[ticker] = 0.0

        except Exception as e:
            CONSOLE.print(f"[bold red]Critical Error fetching Yahoo Finance prices: {e}[/bold red]")

    # Save updated cache
    save_price_cache(cache)
    return price_data


# --- 4. CORE CALCULATION: FIFO P&L (No changes required here, as it handles TRY conversion) ---

def calculate_fifo_pl(transactions, current_prices):
    """
    Calculates Realized and Unrealized P&L using the FIFO method,
    converting all costs/values to USD.
    """
    # 1. Get the current exchange rate
    tryusd_rate = get_exchange_rate('TRY', 'USD')
    # CONSOLE.print(f"[dim]Current TRY/USD Exchange Rate: 1 TRY = ${tryusd_rate:,.4f} USD[/dim]")

    holdings = {}
    total_realized_pl = 0.0

    # Group transactions by Ticker
    for ticker, group in transactions.groupby('Ticker'):

        # Determine the transaction currency (assume it's the same for all transactions of a ticker)
        tx_currency = group['Currency'].iloc[0] if not group.empty else 'USD'

        # Set the conversion rate for NATIVE currency (1.0 for USD, the fetched rate for TRY)
        conversion_rate = tryusd_rate if tx_currency == 'TRY' else 1.0

        buy_lots = deque()
        current_shares = 0.0
        current_cost_basis_usd = 0.0 # Track cost basis in USD
        realized_pl = 0.0

        for _, row in group.iterrows():
            shares = row['Shares']

            # Convert the purchase/sell price (in native currency) to USD
            price_usd = row['Price'] * conversion_rate
            total_cost_usd = shares * price_usd

            if row['Type'] == 'BUY':
                # Store the lot details in USD
                buy_lots.append({'shares': shares, 'price_usd': price_usd, 'total_cost_usd': total_cost_usd})
                current_shares += shares
                current_cost_basis_usd += total_cost_usd

            elif row['Type'] == 'SELL':
                shares_to_sell = shares
                sell_proceeds = total_cost_usd
                cost_basis_sold = 0.0

                # --- FIFO Logic ---
                while shares_to_sell > 0 and buy_lots:
                    oldest_lot = buy_lots.popleft()

                    if oldest_lot['shares'] > shares_to_sell:
                        consumed_shares = shares_to_sell
                        cost_basis_sold += consumed_shares * oldest_lot['price_usd']

                        oldest_lot['shares'] -= consumed_shares
                        oldest_lot['total_cost_usd'] -= consumed_shares * oldest_lot['price_usd']
                        buy_lots.appendleft(oldest_lot)
                        shares_to_sell = 0.0

                    else:
                        consumed_shares = oldest_lot['shares']
                        cost_basis_sold += consumed_shares * oldest_lot['price_usd']
                        shares_to_sell -= consumed_shares

                    current_shares -= consumed_shares
                    current_cost_basis_usd -= consumed_shares * oldest_lot['price_usd']

                realized_pl += sell_proceeds - cost_basis_sold
                # --- End FIFO Logic ---

        total_realized_pl += realized_pl

        # After processing all transactions for this ticker, calculate P&L
        if current_shares > 0 or abs(realized_pl) > 0.01:
            avg_cost_usd = current_cost_basis_usd / current_shares if current_shares > 0 else 0

            current_price_native = current_prices.get(ticker, 0)

            # Convert the current market price (native currency) to USD
            current_price_usd = current_price_native * conversion_rate

            current_value_usd = current_shares * current_price_usd
            unrealized_pl = current_value_usd - current_cost_basis_usd

            holdings[ticker] = {
                'Ticker': ticker,
                'Shares': current_shares,
                'Avg Cost': avg_cost_usd,
                'Current Price': current_price_usd,
                'Current Value': current_value_usd,
                'Realized P&L': realized_pl,
                'Unrealized P&L': unrealized_pl,
                'Total P&L': realized_pl + unrealized_pl
            }
        # Realized P&L only (if holding is 0) is already handled by the structure
        elif abs(realized_pl) > 0.01:
             holdings[ticker] = {
                'Ticker': ticker,
                'Shares': 0.0, 'Avg Cost': 0.0, 'Current Price': 0.0, 'Current Value': 0.0,
                'Realized P&L': realized_pl,
                'Unrealized P&L': 0.0,
                'Total P&L': realized_pl
            }

    holdings_df = pd.DataFrame.from_dict(holdings, orient='index')
    return holdings_df, total_realized_pl


# --- 5. DATA DISPLAY (Terminal Output) ---

def format_pnl(value):
    """Formats P&L with color coding."""
    if value > 0:
        return f"{COLOR_UP}${value:,.2f}[/]"
    elif value < 0:
        return f"{COLOR_DOWN}${value:,.2f}[/]"
    else:
        return f"{COLOR_NEUTRAL}${value:,.2f}[/]"

def display_portfolio(holdings_df, total_realized_pl):
    """Renders the ACTIVE portfolio data (only current holdings) in a Rich Table."""

    table = Table(
        title="[bold cyan]💰 Active Holdings - Current Positions (USD)[/bold cyan]",
        show_header=True,
        header_style="bold magenta on black",
        expand=True,
        border_style="bright_cyan",
        row_styles=["dim", ""]
    )
    table.add_column("🏢 Asset", style="cyan bold", no_wrap=True)
    table.add_column("📊 Shares", justify="right", style="white")
    table.add_column("💵 Avg Cost", justify="right", style="yellow")
    table.add_column("📈 Current", justify="right", style="yellow")
    table.add_column("💰 Value", justify="right", style="bold green")
    table.add_column("✅ Realized", justify="right", style="white")
    table.add_column("⏳ Unrealized", justify="right", style="white")
    table.add_column("🎯 Net P&L", justify="right", style="bold white")

    total_current_value = 0.0
    total_unrealized_pl = 0.0
    total_realized_pl_active = 0.0

    for index, row in holdings_df.iterrows():
        ticker = row['Ticker']
        shares = row['Shares']
        current_value = row['Current Value']
        unrealized_pl = row['Unrealized P&L']
        realized_pl = row['Realized P&L']
        net_pl = row['Total P&L']

        # Only include assets where shares > 0 (ACTIVE HOLDINGS ONLY)
        if shares > 0:
            table.add_row(
                ticker,
                f"{shares:,.2f}",
                f"${row['Avg Cost']:,.2f}",
                f"${row['Current Price']:,.2f}",
                f"[bold white]${current_value:,.2f}[/]",
                format_pnl(realized_pl),
                format_pnl(unrealized_pl),
                format_pnl(net_pl)
            )
            total_current_value += current_value
            total_unrealized_pl += unrealized_pl
            total_realized_pl_active += realized_pl

    # Total Row
    total_net_pl = total_realized_pl_active + total_unrealized_pl

    table.add_section()
    table.add_row(
        "[bold cyan on black]📊 ACTIVE TOTAL[/bold cyan on black]",
        "",
        "",
        "",
        f"[bold yellow on black]${total_current_value:,.2f}[/bold yellow on black]",
        format_pnl(total_realized_pl_active),
        format_pnl(total_unrealized_pl),
        format_pnl(total_net_pl),
        style="bold on black"
    )

    # Enhanced summary panel with better visual hierarchy
    summary_content = (
        f"[bold white on blue]  📈 ACTIVE POSITIONS SUMMARY  [/bold white on blue]\n\n"
        f"[cyan]├─[/cyan] Current Value:        [bold white]${total_current_value:,.2f}[/bold white]\n"
        f"[cyan]├─[/cyan] Realized P&L:         {format_pnl(total_realized_pl_active)}\n"
        f"[cyan]├─[/cyan] Unrealized P&L:       {format_pnl(total_unrealized_pl)}\n"
        f"[cyan]└─[/cyan] [bold]Net P&L (Active):     {format_pnl(total_net_pl)}[/bold]\n\n"
        f"[dim]⏰ Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/dim]\n"
        f"[dim]💡 Prices refresh every 5 minutes[/dim]"
    )
    help_content = (
        "\n[bold white on magenta]  ⌨️  KEYBOARD CONTROLS  [/bold white on magenta]\n"
        "[cyan]├─[/cyan] [bold yellow]P[/bold yellow] → Portfolio  "
        "[cyan]│[/cyan]  [bold yellow]C[/bold yellow] → Closed Positions  "
        "[cyan]│[/cyan]  [bold yellow]T[/bold yellow] → Transactions  "
        "[cyan]│[/cyan]  [bold yellow]A[/bold yellow] → Add  "
        "[cyan]│[/cyan]  [bold green]R[/bold green] → Refresh Cache  "
        "[cyan]│[/cyan]  [bold red]Q[/bold red] → Exit"
    )
    panel = Panel(
        Group(table, "\n", summary_content, help_content),
        title="[bold yellow on blue] 📊 LIVE PORTFOLIO TRACKER [/bold yellow on blue]",
        border_style="bright_yellow",
        padding=(1, 2)
    )
    return panel

def display_closed_positions(holdings_df, total_realized_pl):
    """Displays CLOSED/FINISHED positions with realized P&L only."""
    
    table = Table(
        title="[bold cyan]🔒 Closed Positions - Fully Exited (USD)[/bold cyan]",
        show_header=True,
        header_style="bold magenta on black",
        expand=True,
        border_style="bright_magenta",
        row_styles=["dim", ""]
    )
    table.add_column("🏢 Asset", style="cyan bold", no_wrap=True)
    table.add_column("✅ Realized P&L", justify="right", style="white")
    table.add_column("📊 Status", style="dim", justify="center")

    total_closed_realized_pl = 0.0
    closed_count = 0

    for index, row in holdings_df.iterrows():
        ticker = row['Ticker']
        shares = row['Shares']
        realized_pl = row['Realized P&L']

        # Only include positions that are CLOSED (shares == 0) AND have realized P&L
        if shares == 0 and abs(realized_pl) > 0.01:
            status_icon = "📈" if realized_pl > 0 else "📉"
            table.add_row(
                ticker,
                format_pnl(realized_pl),
                f"{status_icon} Closed"
            )
            total_closed_realized_pl += realized_pl
            closed_count += 1

    # If no closed positions
    if closed_count == 0:
        table.add_row(
            "[dim]No closed positions yet[/dim]",
            "[dim]-[/dim]",
            "[dim]-[/dim]"
        )
    else:
        # Total Row
        table.add_section()
        table.add_row(
            "[bold cyan on black]📊 TOTAL CLOSED[/bold cyan on black]",
            format_pnl(total_closed_realized_pl),
            f"[bold white]{closed_count} positions[/bold white]",
            style="bold on black"
        )

    # Summary content
    summary_content = (
        f"[bold white on blue]  🔒 CLOSED POSITIONS SUMMARY  [/bold white on blue]\n\n"
        f"[cyan]├─[/cyan] Total Closed Positions: [bold white]{closed_count}[/bold white]\n"
        f"[cyan]└─[/cyan] [bold]Total Realized P&L:    {format_pnl(total_closed_realized_pl)}[/bold]\n\n"
        f"[dim]These are positions you've fully exited (sold all shares)[/dim]"
    )
    help_content = (
        "\n[bold white on magenta]  ⌨️  KEYBOARD CONTROLS  [/bold white on magenta]\n"
        "[cyan]├─[/cyan] [bold yellow]P[/bold yellow] → Portfolio  "
        "[cyan]│[/cyan]  [bold yellow]C[/bold yellow] → Closed Positions  "
        "[cyan]│[/cyan]  [bold yellow]T[/bold yellow] → Transactions  "
        "[cyan]│[/cyan]  [bold yellow]A[/bold yellow] → Add  "
        "[cyan]│[/cyan]  [bold green]R[/bold green] → Refresh Cache  "
        "[cyan]│[/cyan]  [bold red]Q[/bold red] → Exit"
    )

    panel = Panel(
        Group(table, "\n", summary_content, help_content),
        title="[bold magenta on blue] 🔒 CLOSED POSITIONS [/bold magenta on blue]",
        border_style="bright_magenta",
        padding=(1, 2)
    )
    return panel

def display_transactions(transactions):
    """Displays the transactions in a Rich Table."""
    table = Table(
        title="[bold cyan]📜 Transaction History[/bold cyan]",
        show_header=True,
        header_style="bold magenta on black",
        expand=True,
        border_style="bright_green",
        row_styles=["dim", ""]
    )
    table.add_column("📅 Date", style="yellow", no_wrap=True)
    table.add_column("🏢 Ticker", style="cyan bold")
    table.add_column("📝 Type", style="white")
    table.add_column("📊 Shares", justify="right", style="white")
    table.add_column("💵 Price", justify="right", style="yellow")
    table.add_column("💱 Currency", style="white")
    table.add_column("📌 Notes", style="dim")

    for _, row in transactions.iterrows():
        type_styled = f"[bold green]{row['Type']}[/bold green]" if row['Type'] == 'BUY' else f"[bold red]{row['Type']}[/bold red]"
        table.add_row(
            str(row['Date'].date()),
            str(row['Ticker']),
            type_styled,
            f"{row['Shares']:,.2f}",
            f"{row['Price']:,.2f}",
            str(row['Currency']),
            str(row['Notes'])
        )

    help_content = (
        "\n[bold white on magenta]  ⌨️  KEYBOARD CONTROLS  [/bold white on magenta]\n"
        "[cyan]├─[/cyan] [bold yellow]P[/bold yellow] → Portfolio  "
        "[cyan]│[/cyan]  [bold yellow]C[/bold yellow] → Closed Positions  "
        "[cyan]│[/cyan]  [bold yellow]T[/bold yellow] → Transactions  "
        "[cyan]│[/cyan]  [bold yellow]A[/bold yellow] → Add  "
        "[cyan]│[/cyan]  [bold green]R[/bold green] → Refresh Cache  "
        "[cyan]│[/cyan]  [bold red]Q[/bold red] → Exit"
    )

    stats_content = (
        f"[bold white on blue]  📊 TRANSACTION STATS  [/bold white on blue]\n\n"
        f"[cyan]├─[/cyan] Total Transactions: [bold white]{len(transactions)}[/bold white]\n"
        f"[cyan]├─[/cyan] BUY Orders:         [bold green]{len(transactions[transactions['Type'] == 'BUY'])}[/bold green]\n"
        f"[cyan]└─[/cyan] SELL Orders:        [bold red]{len(transactions[transactions['Type'] == 'SELL'])}[/bold red]"
    )

    panel = Panel(
        Group(table, "\n", stats_content, help_content),
        title="[bold green on blue] 📜 TRANSACTION HISTORY [/bold green on blue]",
        border_style="bright_green",
        padding=(1, 2)
    )
    return panel


# --- 6. MAIN APPLICATION LOGIC ---

def add_transaction_menu(transactions):
    """Prompts the user to add a new transaction with enhanced UI."""
    from rich.prompt import Prompt
    from rich.panel import Panel
    import sys
    import termios
    global original_terminal_settings

    # Restore normal terminal mode for input
    if original_terminal_settings:
        try:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, original_terminal_settings)
        except:
            pass

    try:
        # Display fancy header
        header = Panel(
            "[bold white]Please enter the transaction details below[/bold white]\n"
            "[dim]Press Ctrl+C to cancel and return to portfolio[/dim]",
            title="[bold cyan on blue] ➕ ADD NEW TRANSACTION ➕ [/bold cyan on blue]",
            border_style="bright_cyan",
            padding=(1, 2)
        )
        CONSOLE.print(header)

        # Ticker input
        ticker = Prompt.ask(
            "\n[cyan]🏢 Ticker[/cyan] [dim](e.g., AAPL, GARAN.IS, YZG-TEFAS)[/dim]"
        ).strip().upper()

        # Transaction type
        type_str = Prompt.ask(
            "[cyan]📝 Type[/cyan]",
            choices=["BUY", "SELL"],
            default="BUY"
        ).upper()

        # Shares input
        while True:
            try:
                shares = float(Prompt.ask("[cyan]📊 Shares/Units[/cyan]"))
                if shares > 0:
                    break
                CONSOLE.print("[bold red]❌ Shares must be positive![/bold red]")
            except ValueError:
                CONSOLE.print("[bold red]❌ Invalid number. Please enter a numerical value.[/bold red]")

        # Price input
        while True:
            try:
                price = float(Prompt.ask("[cyan]💵 Price per Share/Unit[/cyan] [dim](native currency)[/dim]"))
                if price >= 0:
                    break
                CONSOLE.print("[bold red]❌ Price must be non-negative![/bold red]")
            except ValueError:
                CONSOLE.print("[bold red]❌ Invalid number. Please enter a numerical value.[/bold red]")

        # Gather required details
        date_str = datetime.now().strftime('%Y-%m-%d')

        # Infer currency for common cases
        inferred_currency = 'USD'
        if ticker.endswith('.IS') or '-TEFAS' in ticker:
            inferred_currency = 'TRY'

        currency = Prompt.ask(
            f"[cyan]💱 Currency[/cyan]",
            default=inferred_currency
        ).strip().upper() or inferred_currency

        notes = Prompt.ask("[cyan]📌 Notes[/cyan] [dim](optional)[/dim]", default="").strip()

        # Create new row
        new_row = pd.DataFrame([{
            'Date': pd.to_datetime(date_str),
            'Ticker': ticker,
            'Type': type_str,
            'Shares': shares,
            'Price': price,
            'Currency': currency,
            'Notes': notes
        }])

        # Add to main transactions DataFrame
        transactions = pd.concat([transactions, new_row], ignore_index=True)
        transactions['Date'] = pd.to_datetime(transactions['Date'])

        # Re-sort for FIFO
        transactions['SortOrder'] = transactions['Type'].apply(lambda x: 0 if x == 'BUY' else 1)
        transactions.sort_values(by=['Date', 'SortOrder'], inplace=True)
        transactions.drop(columns=['SortOrder'], inplace=True, errors='ignore')

        save_transactions(transactions)

        # Success message
        success_panel = Panel(
            f"[bold white]Transaction successfully recorded![/bold white]\n\n"
            f"[cyan]├─[/cyan] Ticker: [yellow]{ticker}[/yellow]\n"
            f"[cyan]├─[/cyan] Type: [{'green' if type_str == 'BUY' else 'red'}]{type_str}[/]\n"
            f"[cyan]├─[/cyan] Shares: [white]{shares:,.2f}[/white]\n"
            f"[cyan]├─[/cyan] Price: [yellow]{price:,.2f} {currency}[/yellow]\n"
            f"[cyan]└─[/cyan] Date: [dim]{date_str}[/dim]",
            title="[bold green on black] ✅ SUCCESS ✅ [/bold green on black]",
            border_style="bright_green",
            padding=(1, 2)
        )
        CONSOLE.print(success_panel)
        CONSOLE.print("\n[dim]Returning to portfolio view in 2 seconds...[/dim]")
        time.sleep(2)

    except KeyboardInterrupt:
        CONSOLE.print("\n[bold yellow]⚠️  Transaction cancelled. Returning to portfolio...[/bold yellow]")
        time.sleep(1)
    finally:
        # Restore cbreak mode for keyboard listener
        try:
            import tty
            tty.setcbreak(sys.stdin.fileno())
        except:
            pass

    return transactions


def main_menu():
    """The main application loop - directly starts live view."""
    global current_view, running
    os.system('clear' if os.name != 'nt' else 'cls')

    # Show loading message
    CONSOLE.print("[bold cyan]📊 Loading portfolio data...[/bold cyan]")

    transactions = load_transactions()

    # Start keyboard listener in a separate thread
    listener_thread = threading.Thread(target=keyboard_listener, daemon=True)
    listener_thread.start()

    from rich.live import Live
    last_view = None
    last_update = 0
    panel = None

    try:
        with Live(console=CONSOLE, refresh_per_second=2, screen=False) as live:
            while running:
                now = time.time()
                if current_view == 'add':
                    # Stop live for input
                    live.stop()
                    os.system('clear' if os.name != 'nt' else 'cls')
                    transactions = add_transaction_menu(transactions)
                    current_view = 'portfolio'
                    # Resume live display
                    live.start()
                    last_view = None  # Force update
                    last_update = 0  # Force price refresh
                
                elif current_view == 'refresh_cache':
                    # Stop live for cache refresh
                    live.stop()
                    os.system('clear' if os.name != 'nt' else 'cls')
                    CONSOLE.print("\n[bold yellow]🔄 Refreshing Price Cache...[/bold yellow]\n")
                    if clear_price_cache():
                        CONSOLE.print("[bold green]✓ Cache cleared successfully![/bold green]")
                    else:
                        CONSOLE.print("[bold yellow]⚠ No cache file found or already empty[/bold yellow]")
                    CONSOLE.print("\n[bold cyan]Fetching fresh prices...[/bold cyan]")
                    time.sleep(1)
                    current_view = 'portfolio'
                    # Resume live display
                    live.start()
                    last_view = None  # Force update
                    last_update = 0  # Force price refresh

                # Update view if changed or portfolio needs refresh
                if current_view != last_view or (current_view == 'portfolio' and now - last_update > 300):
                    if current_view == 'portfolio':
                        # Fetch and calculate
                        tickers = transactions['Ticker'].unique().tolist()
                        current_prices = get_current_prices(tickers)
                        holdings_df, total_realized_pl = calculate_fifo_pl(transactions, current_prices)
                        panel = display_portfolio(holdings_df, total_realized_pl)
                        last_update = now
                    elif current_view == 'closed':
                        # Calculate for closed positions
                        tickers = transactions['Ticker'].unique().tolist()
                        current_prices = get_current_prices(tickers)
                        holdings_df, total_realized_pl = calculate_fifo_pl(transactions, current_prices)
                        panel = display_closed_positions(holdings_df, total_realized_pl)
                    elif current_view == 'transactions':
                        panel = display_transactions(transactions)

                    if panel is not None:
                        live.update(panel)
                    last_view = current_view

                time.sleep(0.5)  # Check every 0.5 seconds for better responsiveness
    except KeyboardInterrupt:
        pass
    finally:
        running = False
        # Restore original terminal settings
        if original_terminal_settings:
            try:
                import sys
                import termios
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, original_terminal_settings)
            except:
                pass
        CONSOLE.print("\n[bold green]Portfolio tracker closed. Your data has been saved.[/bold green]")

# --- RUN THE APP ---
def main():
    """Entry point for the portfolio manager"""
    main_menu()

if __name__ == "__main__":
    main()
