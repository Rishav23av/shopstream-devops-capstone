pipeline {
    agent any

    environment {
        APP_IMAGE = 'shopstream-app'
        K8S_NS    = 'capstone'
        VAULT_ADDR = 'http://127.0.0.1:8200'
    }

    stages {
        stage('Checkout') {
            steps { checkout scm }
        }

        stage('Gate 1a - Unit Tests') {
            steps {
                sh 'python3 -m pytest tests/test_unit.py -v --junitxml=junit-unit.xml'
            }
        }

        stage('Gate 1b - Integration Tests') {
            steps {
                sh 'python3 -m pytest tests/test_integration.py -v --junitxml=junit-integration.xml'
            }
        }

        stage('Gate 2 - Container Build') {
            steps {
                sh 'docker build --build-arg APP_VERSION=1.1.0 -t ${APP_IMAGE}:1.1.0 .'
            }
        }

        stage('Gate 3 - DevSecOps (Trivy)') {
            steps {
                sh 'trivy config k8s/'
                sh 'trivy image --severity HIGH,CRITICAL --ignore-unfixed ${APP_IMAGE}:1.1.0'
            }
        }

        stage('Gate 4 - Vault Secret Sync') {
            steps {
                sh 'bash security/sync_vault_secret.sh'
            }
        }

        stage('Deploy - Kubernetes Canary') {
            steps {
                sh 'kubectl apply -f k8s/'
                sh 'kubectl rollout status deploy/shopstream-canary -n ${K8S_NS} --timeout=90s'
            }
        }

        stage('Gate 5 - SLO Verify & Auto-Rollback') {
            steps {
                sh 'bash ops/canary_rollout.sh --verify'
            }
        }
    }

    post {
        always {
            junit 'junit-*.xml'
        }
    }
}
