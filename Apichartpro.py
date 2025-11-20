import pandas as pd
import plotly.graph_objects as go
import webbrowser
import os
import requests
import time

# === 1. FUNGSI PENGAMBIL DATA MENTAH (BAHAN BAKU) ===

def get_coingecko_market_cap(coin_id):
    """
    Mengambil Market Cap saat ini dari API CoinGecko.
    DENGAN RETRY LOGIC SEDERHANA.
    """
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    # Kita coba maksimal 3 kali kalau gagal
    for attempt in range(3):
        try:
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 429:
                print(f"⚠️ Terkena Rate Limit CoinGecko untuk {coin_id}. Menunggu 10 detik...")
                time.sleep(10) # Tunggu lebih lama
                continue # Coba lagi
                
            response.raise_for_status()
            data = response.json()

            if 'market_data' in data and 'market_cap' in data['market_data'] and 'usd' in data['market_data']['market_cap']:
                return data['market_data']['market_cap']['usd']
            else:
                return None

        except Exception as e:
            print(f"❌ Percobaan {attempt+1} gagal untuk {coin_id}: {e}")
            time.sleep(2)
    
    return None


def get_defillama_annualized_revenue(protocol_slug):
    """
    Mengambil Revenue/Fees Tahunan dari API DeFiLlama.
    """
    try:
        url = f"https://api.llama.fi/summary/fees/{protocol_slug}?dataType=dailyFees"
        headers = {'User-Agent': 'Mozilla/5.0'}
        
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        # LOGIKA PRIORITAS (Fees/Revenue)
        if 'total24h' in data and isinstance(data['total24h'], (int, float)) and data['total24h'] > 0:
            print(f"✅ Revenue OK: Menggunakan 'total24h' * 365 untuk {protocol_slug}")
            return data['total24h'] * 365
            
        elif 'dailyRevenue' in data and isinstance(data['dailyRevenue'], (int, float)):
            print(f"✅ Revenue OK: Menggunakan 'dailyRevenue' * 365 untuk {protocol_slug}")
            return data['dailyRevenue'] * 365

        elif 'dailyFees' in data and isinstance(data['dailyFees'], (int, float)):
            print(f"✅ Revenue OK: Menggunakan 'dailyFees' * 365 untuk {protocol_slug}")
            return data['dailyFees'] * 365
            
        else:
            print(f"❌ Gagal: Data revenue 0 atau tidak ditemukan untuk {protocol_slug}")
            return None

    except Exception as e:
        print(f"❌ Error koneksi DeFiLlama {protocol_slug}: {e}")
        return None


def create_financial_scanner_dashboard():
    # === 1. DAFTAR PROYEK ===
    projects_to_scan = {
        'Uniswap': ('uniswap', 'uniswap'),
        'Aave': ('aave', 'aave'),
        'Lido': ('lido', 'lido-dao'),
        'MakerDAO': ('makerdao', 'maker'),
        'SushiSwap': ('sushiswap', 'sushi'),
        'GMX': ('gmx', 'gmx'),
        'Curve': ('curve-finance', 'curve-dao-token')
    }

    print("🚀 Memulai Financial Scanner Pro...")
    print("="*50)
    results = []

    # === 2. LOOP DATA PROCESSING ===
    for display_name, (llama_slug, cg_id) in projects_to_scan.items():
        print(f"\n🔍 Memproses: {display_name}...")

        # Ambil Data
        market_cap = get_coingecko_market_cap(cg_id)
        annual_revenue = get_defillama_annualized_revenue(llama_slug)

        # Hitung Ratio
        if market_cap and annual_revenue and annual_revenue > 0:
            ps_ratio = market_cap / annual_revenue
            
            results.append({
                'Project': display_name,
                'Market Cap (M)': market_cap / 1_000_000,
                'Revenue (Annualized) (M)': annual_revenue / 1_000_000,
                'P/S Ratio': ps_ratio
            })
            print(f"💰 SUKSES: P/S Ratio {display_name} = {ps_ratio:.2f}x")
        else:
            print(f"⚠️ SKIP: Data tidak lengkap (MCap: {market_cap}, Rev: {annual_revenue})")

        # Jeda agar CoinGecko tidak marah
        time.sleep(3)

    # === 3. VISUALISASI ===
    if not results:
        print("\n❌ FATAL: Tidak ada data. Cek koneksi internet.")
        return

    df = pd.DataFrame(results)
    df = df.sort_values(by='P/S Ratio', ascending=True)

    print("\n=== 📊 HASIL ANALISIS ===")
    # PERBAIKAN DISINI: Menggunakan .to_string() agar tidak butuh 'tabulate'
    print(df[['Project', 'P/S Ratio', 'Revenue (Annualized) (M)']].to_string(index=False))

    # Buat Bar Chart
    print("\n🎨 Membuat Visualisasi Plotly...")
    fig = go.Figure()

    colors = ['#2ecc71' if x < 10 else '#3498db' if x < 30 else '#e74c3c' for x in df['P/S Ratio']]

    fig.add_trace(go.Bar(
        x=df['Project'],
        y=df['P/S Ratio'],
        text=df['P/S Ratio'].apply(lambda x: f'{x:.2f}x'),
        textposition='auto',
        marker_color=colors
    ))

    fig.update_traces(
        hovertemplate="<b>%{x}</b><br>P/S Ratio: <b>%{y:.2f}x</b><br>MCap: $%{customdata[0]:,.1f}M<br>Rev: $%{customdata[1]:,.1f}M<extra></extra>",
        customdata=df[['Market Cap (M)', 'Revenue (Annualized) (M)']]
    )

    fig.update_layout(
        title="<b>DeFi Valuation Scanner: P/S Ratio</b>",
        xaxis_title="Proyek",
        yaxis_title="P/S Ratio (x)",
        template='plotly_white',
        height=600
    )

    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(SCRIPT_DIR, "crypto_ps_scanner_result.html")
    fig.write_html(output_file)
    print(f"\n✅ Dashboard siap! File: {output_file}")
    webbrowser.open('file://' + output_file)

if __name__ == "__main__":
    create_financial_scanner_dashboard()