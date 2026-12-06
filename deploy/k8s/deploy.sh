#!/bin/bash
# RiskAgent-AgenticRAG k8s 部署脚本 (risk-rag 命名空间 + Milvus Lite 3.2)
# 用法: ./deploy/k8s/deploy.sh [build|apply|all|status]

set -e

NAMESPACE="risk-rag"
K8S_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$K8S_DIR/../.." && pwd)"

ACTION="${1:-all}"

build_image() {
    echo "==== 构建 Docker 镜像 ===="
    cd "$PROJECT_ROOT"
    docker build -t ghcr.io/zheng-chuan/riskagent-agenticrag:latest .
    echo "==== 镜像构建完成 ===="
}

apply_manifests() {
    echo "==== 部署 k8s manifests ($NAMESPACE) ===="
    kubectl apply -f "$K8S_DIR/00-namespace.yaml"
    kubectl apply -f "$K8S_DIR/01-configmap.yaml"
    if [ -f "$K8S_DIR/02-secret.yaml" ]; then
        kubectl apply -f "$K8S_DIR/02-secret.yaml"
    else
        echo "提示: 未找到 02-secret.yaml，跳过 Secret 创建 (请确保集群内已存在 riskagent-secret)"
    fi
    kubectl apply -f "$K8S_DIR/20-redis.yaml"
    kubectl apply -f "$K8S_DIR/30-app.yaml"
    kubectl apply -f "$K8S_DIR/40-ingress.yaml"
    echo "==== k8s manifests 部署完成 ===="
}

wait_pods() {
    echo "==== 等待 Pod 就绪 ===="
    kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=redis -n "$NAMESPACE" --timeout=60s || true
    kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=riskagent-api -n "$NAMESPACE" --timeout=240s || true
    echo "==== Pod 状态 ===="
    kubectl get pods -n "$NAMESPACE"
}

show_status() {
    echo "==== 服务与 Ingress 状态 ===="
    kubectl get svc,ingress -n "$NAMESPACE"
    echo ""
    echo "==== Pod 状态 ===="
    kubectl get pods -n "$NAMESPACE"
}

case "$ACTION" in
    build)
        build_image
        ;;
    apply)
        apply_manifests
        wait_pods
        show_status
        ;;
    all)
        build_image
        apply_manifests
        wait_pods
        show_status
        ;;
    status)
        show_status
        ;;
    *)
        echo "用法: $0 [build|apply|all|status]"
        exit 1
        ;;
esac
