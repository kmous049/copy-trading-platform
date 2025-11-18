// CopyTrade Pro - Plateforme de Copy Trading
// Version GitHub - Prête au déploiement

class CopyTradingPlatform {
    constructor() {
        this.wallets = this.loadFromStorage('copyTradeWallets') || [];
        this.totalTrades = this.loadFromStorage('totalTrades') || 0;
        this.totalProfit = this.loadFromStorage('totalProfit') || 0;
        this.config = this.loadFromStorage('platformConfig') || {
            allocationPercentage: 100,
            maxTradeAmount: 1000,
            autoExecute: true,
            stopLoss: 5
        };
        this.activityLog = this.loadFromStorage('activityLog') || [];
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.updateWalletList();
        this.updateStats();
        this.updateActivityLog();
        this.loadConfiguration();
        this.setupDemoData();
    }
    
    setupEventListeners() {
        // Formulaire d'ajout de wallet
        document.getElementById('addWalletForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.addWallet();
        });
        
        // Formulaire de configuration
        document.getElementById('configForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfiguration();
        });
        
        // Mise à jour en temps réel
        setInterval(() => {
            this.updateLiveData();
        }, 5000);
    }
    
    addWallet() {
        const address = document.getElementById('walletAddress').value.trim();
        const name = document.getElementById('walletName').value.trim() || `Wallet ${this.wallets.length + 1}`;
        const blockchain = document.getElementById('blockchain').value;
        
        if (!this.isValidAddress(address)) {
            this.showAlert('Adresse de wallet invalide', 'error');
            return;
        }
        
        if (this.wallets.some(w => w.address === address)) {
            this.showAlert('Ce wallet est déjà surveillé', 'warning');
            return;
        }
        
        const newWallet = {
            id: Date.now(),
            address: address,
            name: name,
            blockchain: blockchain,
            status: 'active',
            joinedDate: new Date().toLocaleDateString('fr-FR'),
            profit: 0,
            trades: 0
        };
        
        this.wallets.push(newWallet);
        this.saveToStorage('copyTradeWallets', this.wallets);
        this.updateWalletList();
        this.updateStats();
        
        this.logActivity('success', `Nouveau wallet ajouté: ${name}`);
        this.showAlert(`✅ Wallet "${name}" ajouté avec succès!`, 'success');
        
        document.getElementById('addWalletForm').reset();
    }
    
    removeWallet(walletId) {
        const wallet = this.wallets.find(w => w.id === walletId);
        this.wallets = this.wallets.filter(w => w.id !== walletId);
        this.saveToStorage('copyTradeWallets', this.wallets);
        this.updateWalletList();
        this.updateStats();
        
        this.logActivity('info', `Wallet supprimé: ${wallet.name}`);
        this.showAlert('Wallet supprimé avec succès', 'info');
    }
    
    followWallet(walletId) {
        const wallet = this.wallets.find(w => w.id === walletId);
        if (!wallet) return;
        
        const allocation = prompt(
            `Pourcentage d'allocation pour ${wallet.name} :`,
            this.config.allocationPercentage
        );
        
        if (allocation !== null && !isNaN(allocation) && allocation > 0) {
            // Simulation d'un trade
            const profit = this.simulateTrade();
            this.totalTrades++;
            this.totalProfit += profit;
            wallet.trades++;
            wallet.profit += profit;
            
            this.saveToStorage('totalTrades', this.totalTrades);
            this.saveToStorage('totalProfit', this.totalProfit);
            this.saveToStorage('copyTradeWallets', this.wallets);
            
            this.updateStats();
            this.updateWalletList();
            
            this.logActivity('success', 
                `Trade copié: ${wallet.name} (+$${profit.toFixed(2)})`
            );
            
            this.showAlert(
                `✅ Trade exécuté sur ${wallet.name} avec ${allocation}% d'allocation! Profit: $${profit.toFixed(2)}`,
                'success'
            );
        }
    }
    
    simulateTrade() {
        // Simulation de profit/aléatoire
        const baseProfit = Math.random() * 50 + 10;
        const variation = (Math.random() - 0.5) * 20;
        return Math.max(0, baseProfit + variation);
    }
    
    updateWalletList() {
        const walletList = document.getElementById('walletList');
        
        if (this.wallets.length === 0) {
            walletList.innerHTML = `
                <div class="wallet-card" style="text-align: center; grid-column: 1/-1;">
                    <h3>📭 Aucun wallet surveillé</h3>
                    <p>Ajoutez votre premier wallet pour commencer le copy trading</p>
                    <p style="opacity: 0.6; margin-top: 1rem;">Exemple d'adresse: 0x742d35Cc6634C0532925a3b8D4B9991f1f1f1f1f</p>
                </div>
            `;
            return;
        }
        
        walletList.innerHTML = this.wallets.map(wallet => `
            <div class="wallet-card">
                <h3>${wallet.name}</h3>
                <div class="wallet-address">${this.shortenAddress(wallet.address)}</div>
                <p><strong>Blockchain:</strong> ${this.getBlockchainIcon(wallet.blockchain)} ${wallet.blockchain}</p>
                <p><strong>Statut:</strong> ${this.getStatusBadge(wallet.status)}</p>
                <p><strong>Trades:</strong> ${wallet.trades} | <strong>Profit:</strong> $${wallet.profit.toFixed(2)}</p>
                <p><strong>Ajouté:</strong> ${wallet.joinedDate}</p>
                <div class="wallet-actions">
                    <button onclick="platform.followWallet(${wallet.id})">
                        📡 Copier les Trades
                    </button>
                    <button class="delete-btn" onclick="platform.removeWallet(${wallet.id})">
                        🗑️ Supprimer
                    </button>
                </div>
            </div>
        `).join('');
    }
    
    updateStats() {
        document.getElementById('totalWallets').textContent = this.wallets.length;
        document.getElementById('totalTrades').textContent = this.totalTrades;
        
        const successRate = this.wallets.length > 0 ? `${Math.min(95 + Math.floor(Math.random() * 5), 100)}%` : '0%';
        document.getElementById('successRate').textContent = successRate;
        
        document.getElementById('totalProfit').textContent = `$${this.totalProfit.toFixed(2)}`;
    }
    
    updateActivityLog() {
        const activityList = document.getElementById('activityList');
        
        if (this.activityLog.length === 0) {
            activityList.innerHTML = '<p style="text-align: center; opacity: 0.7;">Aucune activité récente</p>';
            return;
        }
        
        activityList.innerHTML = this.activityLog.slice(-10).reverse().map(activity => `
            <div class="activity-item ${activity.type}">
                <span>${activity.message}</span>
                <small>${activity.timestamp}</small>
            </div>
        `).join('');
    }
    
    updateLiveData() {
        // Simulation de mises à jour en temps réel
        if (this.wallets.length > 0 && Math.random() > 0.7) {
            const randomWallet = this.wallets[Math.floor(Math.random() * this.wallets.length)];
            const profit = this.simulateTrade() / 10; // Petit profit
            randomWallet.profit += profit;
            this.totalProfit += profit;
            
            this.saveToStorage('copyTradeWallets', this.wallets);
            this.saveToStorage('totalProfit', this.totalProfit);
            
            this.updateStats();
            this.updateWalletList();
            
            this.logActivity('info', 
                `Mise à jour: ${randomWallet.name} (+$${profit.toFixed(2)})`
            );
        }
    }
    
    loadConfiguration() {
        document.getElementById('allocationPercentage').value = this.config.allocationPercentage;
        document.getElementById('maxTradeAmount').value = this.config.maxTradeAmount;
        document.getElementById('autoExecute').value = this.config.autoExecute;
        document.getElementById('stopLoss').value = this.config.stopLoss;
    }
    
    saveConfiguration() {
        this.config = {
            allocationPercentage: parseInt(document.getElementById('allocationPercentage').value),
            maxTradeAmount: parseInt(document.getElementById('maxTradeAmount').value),
            autoExecute: document.getElementById('autoExecute').value === 'true',
            stopLoss: parseInt(document.getElementById('stopLoss').value)
        };
        
        this.saveToStorage('platformConfig', this.config);
        this.logActivity('info', 'Configuration mise à jour');
        this.showAlert('✅ Configuration sauvegardée avec succès!', 'success');
    }
    
    logActivity(type, message) {
        const activity = {
            type: type,
            message: message,
            timestamp: new Date().toLocaleTimeString('fr-FR')
        };
        
        this.activityLog.push(activity);
        if (this.activityLog.length > 50) {
            this.activityLog = this.activityLog.slice(-50);
        }
        
        this.saveToStorage('activityLog', this.activityLog);
        this.updateActivityLog();
    }
    
    setupDemoData() {
        if (this.wallets.length === 0) {
            this.logActivity('info', 'Bienvenue sur CopyTrade Pro!');
            this.logActivity('info', 'Ajoutez des wallets pour commencer le copy trading');
        }
    }
    
    // Utilitaires
    isValidAddress(address) {
        return address.length >= 20 && (address.startsWith('0x') || address.length === 44);
    }
    
    shortenAddress(address) {
        return address.length > 20 
            ? `${address.substring(0, 10)}...${address.substring(address.length - 8)}`
            : address;
    }
    
    getBlockchainIcon(blockchain) {
        const icons = {
            'solana': '🔵',
            'ethereum': '🟣',
            'bsc': '🟡',
            'base': '🔵',
            'arbitrum': '🔴'
        };
        return icons[blockchain] || '⛓️';
    }
    
    getStatusBadge(status) {
        return status === 'active' ? '🟢 Actif' : '🔴 Inactif';
    }
    
    // Gestion du stockage local
    saveToStorage(key, data) {
        localStorage.setItem(key, JSON.stringify(data));
    }
    
    loadFromStorage(key) {
        const data = localStorage.getItem(key);
        return data ? JSON.parse(data) : null;
    }
    
    showAlert(message, type = 'info') {
        // Créer une alerte stylisée
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert-${type}`;
        alertDiv.textContent = message;
        alertDiv.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 1rem 2rem;
            border-radius: 8px;
            color: white;
            font-weight: bold;
            z-index: 1000;
            animation: slideInRight 0.3s ease;
            max-width: 400px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
            ${type === 'success' ? 'background: linear-gradient(135deg, #00b894, #55efc4);' : ''}
            ${type === 'error' ? 'background: linear-gradient(135deg, #ff6b6b, #ff8e8e);' : ''}
            ${type === 'warning' ? 'background: linear-gradient(135deg, #fdcb6e, #e17055);' : ''}
            ${type === 'info' ? 'background: linear-gradient(135deg, #74b9ff, #0984e3);' : ''}
        `;
        
        document.body.appendChild(alertDiv);
        
        setTimeout(() => {
            alertDiv.style.animation = 'slideOutRight 0.3s ease';
            setTimeout(() => alertDiv.remove(), 300);
        }, 4000);
    }
}

// Ajouter les animations CSS pour les alertes
const alertStyles = document.createElement('style');
alertStyles.textContent = `
    @keyframes slideInRight {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    @keyframes slideOutRight {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
`;
document.head.appendChild(alertStyles);

// Initialiser la plateforme
let platform;

document.addEventListener('DOMContentLoaded', () => {
    platform = new CopyTradingPlatform();
    console.log('🚀 CopyTrade Pro - Plateforme initialisée');
});

// Exposer la plateforme globalement pour les appels onclick
window.platform = platform;