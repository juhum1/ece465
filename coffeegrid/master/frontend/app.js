var app = angular.module('CoffeeGridApp', ['ngMaterial', 'ngMessages']);

app.config(function ($mdThemingProvider) {
    var cooperMaroon = $mdThemingProvider.extendPalette('red', {
        '500': '#990000',
        'contrastDefaultColor': 'light'
    });
    $mdThemingProvider.definePalette('cooperMaroon', cooperMaroon);
    $mdThemingProvider.theme('default')
        .primaryPalette('cooperMaroon')
        .accentPalette('amber');
});

app.controller('MainController', function ($scope, $http, $mdToast, $interval) {
    $scope.isLoggedIn = true;
    $scope.username   = "";
    $scope.loginData  = {};

    // CHANGED: order-specific state
    $scope.orders          = [];
    $scope.connectedNodes  = [];
    $scope.logs            = [];
    $scope.placing         = false;
    $scope.newOrder        = { name: "", drink: "Latte", size: "medium" };
    $scope.drinks          = ["Latte", "Cappuccino", "Espresso", "Americano", "Mocha", "Flat White", "Cold Brew"];

    $scope.login = function () {
        if ($scope.loginData.username && $scope.loginData.password) {
            $scope.isLoggedIn  = true;
            $scope.username    = $scope.loginData.username;
            $scope.refreshOrders();
            $scope.refreshNodes();
        }
    };

    $scope.logout = function () {
        $scope.isLoggedIn  = false;
        $scope.username    = "";
        $scope.loginData   = {};
    };

    $scope.showToast = function (message) {
        $mdToast.show(
            $mdToast.simple()
                .textContent(message)
                .position('bottom right')
                .hideDelay(3000)
        );
    };

    // CHANGED: fetch orders instead of files
    $scope.refreshOrders = function () {
        $http.get('/orders').then(function (res) {
            $scope.orders = res.data.orders;
        }, function (err) {
            console.error("Error fetching orders", err);
        });
    };

    $scope.refreshNodes = function () {
        $http.get('/nodes').then(function (res) {
            $scope.connectedNodes = res.data.connected_workers;
        }, function (err) {
            console.error("Error fetching nodes", err);
        });
    };

    $scope.refreshLogs = function () {
        $http.get('/logs').then(function (res) {
            $scope.logs = res.data.logs;
        }, function (err) {
            console.error("Error fetching logs", err);
        });
    };

    $scope.$watchCollection('logs', function (newVal, oldVal) {
        if (newVal !== oldVal) {
            setTimeout(function () {
                var consoleDiv = document.getElementById('logConsole');
                if (consoleDiv) consoleDiv.scrollTop = consoleDiv.scrollHeight;
            }, 50);
        }
    });

    $interval(function () {
        if ($scope.isLoggedIn) {
            $scope.refreshNodes();
            $scope.refreshLogs();
            $scope.refreshOrders();
        }
    }, 2000);

    // CHANGED: placeOrder replaces uploadFile + processImage
    $scope.placeOrder = function () {
        if (!$scope.newOrder.name || !$scope.newOrder.drink) {
            $scope.showToast("Please fill in your name and drink.");
            return;
        }
        $scope.placing = true;
        $http.post('/order', {
            name:  $scope.newOrder.name,
            drink: $scope.newOrder.drink,
            size:  $scope.newOrder.size
        }).then(function (res) {
            $scope.placing = false;
            $scope.showToast("Order #" + res.data.order_id + " placed!");
            $scope.newOrder.name = "";  // clear name; keep drink/size preference
            $scope.refreshOrders();
        }, function (err) {
            $scope.placing = false;
            $scope.showToast("Error placing order: " + (err.data && err.data.detail || err.statusText));
        });
    };

    // CHANGED: helpers for order status display
    $scope.statusIcon = function (status) {
        return { queued: 'hourglass_empty', preparing: 'local_cafe', done: 'check_circle' }[status] || 'help';
    };

    $scope.statusColor = function (status) {
        return { queued: '#888', preparing: '#ffb300', done: '#4caf50' }[status] || '#888';
    };

    $scope.queuedOrders    = function () { return $scope.orders.filter(function(o){ return o.status === 'queued'; }); };
    $scope.preparingOrders = function () { return $scope.orders.filter(function(o){ return o.status === 'preparing'; }); };
    $scope.doneOrders      = function () { return $scope.orders.filter(function(o){ return o.status === 'done'; }); };
});
