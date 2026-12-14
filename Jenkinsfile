
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                echo 'BankSphere source code checked out successfully.'
            }
        }

        stage('Verify Project') {
            steps {
                sh 'git --version'
                sh 'test -f docker-compose.yml'
                echo 'Project files verified successfully.'
            }
        }
    }
}
